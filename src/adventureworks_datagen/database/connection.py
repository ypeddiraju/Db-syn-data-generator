"""
Database connection management module.
Handles SQL Server connections with proper error handling and connection pooling.
"""

import pyodbc
import structlog
from typing import Optional, Dict, Any, List, Tuple
from contextlib import contextmanager
import time

from ..utils.exceptions import DatabaseConnectionError, DatabaseQueryError

logger = structlog.get_logger(__name__)


class DatabaseConnection:
    """Manages SQL Server database connections with proper error handling."""
    
    def __init__(self, 
                 server: str,
                 database: str,
                 username: Optional[str] = None,
                 password: Optional[str] = None,
                 use_windows_auth: bool = True,
                 connection_timeout: int = 30,
                 command_timeout: int = 300,
                 driver: str = "ODBC Driver 17 for SQL Server",
                 port: Optional[int] = None):
        """
        Initialize database connection configuration.
        
        Args:
            server: SQL Server instance name
            database: Database name
            username: SQL Server username (if not using Windows auth)
            password: SQL Server password (if not using Windows auth)
            use_windows_auth: Whether to use Windows authentication
            connection_timeout: Connection timeout in seconds
            command_timeout: Command timeout in seconds
            driver: ODBC driver name
            port: SQL Server port number (optional)
        """
        self.server = server
        self.database = database
        self.username = username
        self.password = password
        self.use_windows_auth = use_windows_auth
        self.connection_timeout = connection_timeout
        self.command_timeout = command_timeout
        self.driver = driver
        self.port = port
        self.connection: Optional[pyodbc.Connection] = None
        self.cursor: Optional[pyodbc.Cursor] = None
        
        logger.info("Database connection initialized", 
                   server=server, database=database)
    
    def _build_connection_string(self) -> str:
        """Build ODBC connection string based on configuration."""
        # Handle server with port
        server_part = f"{self.server},{self.port}" if self.port else self.server
        
        parts = [
            f"DRIVER={{{self.driver}}}",
            f"SERVER={server_part}",
            f"DATABASE={self.database}",
            f"Connection Timeout={self.connection_timeout}",
            "TrustServerCertificate=yes",  # For cloud SQL connections
            "Encrypt=yes",  # Enable encryption
        ]
        
        if self.use_windows_auth:
            parts.append("Trusted_Connection=yes")
        else:
            if not self.username or not self.password:
                raise DatabaseConnectionError(
                    "Username and password required when not using Windows authentication"
                )
            parts.extend([
                f"UID={self.username}",
                f"PWD={self.password}"
            ])
        
        return ";".join(parts)
    
    def connect(self) -> None:
        """Establish database connection."""
        try:
            connection_string = self._build_connection_string()
            
            logger.info("Establishing database connection...")
            start_time = time.time()
            
            self.connection = pyodbc.connect(connection_string)
            self.cursor = self.connection.cursor()
            
            # Set command timeout on connection
            if self.connection:
                self.connection.timeout = self.command_timeout
            
            connection_time = time.time() - start_time
            logger.info("Database connection established", 
                       connection_time=f"{connection_time:.2f}s")
                       
        except pyodbc.Error as e:
            error_msg = f"Failed to connect to database: {str(e)}"
            logger.error("Database connection failed", error=str(e))
            raise DatabaseConnectionError(error_msg) from e
    
    def disconnect(self) -> None:
        """Close database connection."""
        try:
            if self.cursor:
                self.cursor.close()
                self.cursor = None
                
            if self.connection:
                self.connection.close()
                self.connection = None
                
            logger.info("Database connection closed")
            
        except pyodbc.Error as e:
            logger.warning("Error closing database connection", error=str(e))
    
    def is_connected(self) -> bool:
        """Check if database connection is active."""
        try:
            if not self.connection or not self.cursor:
                return False
            
            # Test connection with a simple query
            self.cursor.execute("SELECT 1")
            return True
            
        except (pyodbc.Error, AttributeError):
            return False
    
    def execute_query(self, query: str, params: Optional[Tuple] = None) -> List[Tuple]:
        """
        Execute a SELECT query and return results.
        
        Args:
            query: SQL query string
            params: Query parameters tuple
            
        Returns:
            List of result tuples
        """
        if not self.is_connected():
            raise DatabaseConnectionError("Database connection not established")
        
        try:
            logger.debug("Executing query", query=query[:100])
            start_time = time.time()
            
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            
            results = self.cursor.fetchall()
            execution_time = time.time() - start_time
            
            logger.debug("Query executed successfully", 
                        execution_time=f"{execution_time:.2f}s",
                        result_count=len(results))
            
            return results
            
        except pyodbc.Error as e:
            error_msg = f"Query execution failed: {str(e)}"
            logger.error("Query execution failed", 
                        query=query[:100], error=str(e))
            raise DatabaseQueryError(error_msg) from e
    
    def execute_batch(self, query: str, param_list: List[Tuple]) -> int:
        """
        Execute a batch of INSERT/UPDATE statements.
        
        Args:
            query: SQL statement string
            param_list: List of parameter tuples
            
        Returns:
            Number of affected rows
        """
        if not self.is_connected():
            raise DatabaseConnectionError("Database connection not established")
        
        if not param_list:
            return 0
        
        try:
            logger.debug("Executing batch operation", 
                        query=query[:100], batch_size=len(param_list))
            start_time = time.time()
            
            self.cursor.executemany(query, param_list)
            affected_rows = self.cursor.rowcount
            self.connection.commit()
            
            execution_time = time.time() - start_time
            logger.debug("Batch operation completed", 
                        execution_time=f"{execution_time:.2f}s",
                        affected_rows=affected_rows)
            
            return affected_rows
            
        except pyodbc.Error as e:
            error_msg = f"Batch execution failed: {str(e)}"
            logger.error("Batch execution failed", 
                        query=query[:100], error=str(e))
            # Rollback on error
            try:
                self.connection.rollback()
            except:
                pass
            raise DatabaseQueryError(error_msg) from e
    
    def execute_scalar(self, query: str, params: Optional[Tuple] = None) -> Any:
        """
        Execute query and return single scalar value.
        
        Args:
            query: SQL query string
            params: Query parameters tuple
            
        Returns:
            Single scalar value or None
        """
        results = self.execute_query(query, params)
        if results and len(results) > 0 and len(results[0]) > 0:
            return results[0][0]
        return None
    
    def get_table_row_count(self, table_name: str) -> int:
        """Get current row count for a table."""
        try:
            query = f"SELECT COUNT(*) FROM {table_name}"
            result = self.execute_scalar(query)
            return result if result is not None else 0
        except DatabaseQueryError:
            logger.warning("Could not get row count for table", table=table_name)
            return 0
    
    def table_exists(self, table_name: str) -> bool:
        """Check if a table exists in the database."""
        try:
            parts = table_name.split('.')
            if len(parts) == 2:
                schema, table = parts
            else:
                schema, table = 'dbo', parts[0]
            
            query = """
            SELECT COUNT(*) 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
            """
            result = self.execute_scalar(query, (schema, table))
            return result > 0
        except DatabaseQueryError:
            return False
    
    @contextmanager
    def transaction(self):
        """Context manager for database transactions."""
        if not self.is_connected():
            raise DatabaseConnectionError("Database connection not established")
        
        try:
            # Begin transaction
            yield self
            self.connection.commit()
            logger.debug("Transaction committed")
            
        except Exception as e:
            try:
                self.connection.rollback()
                logger.warning("Transaction rolled back", error=str(e))
            except:
                pass
            raise
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
        
    def __del__(self):
        """Cleanup on object destruction."""
        try:
            self.disconnect()
        except:
            pass
