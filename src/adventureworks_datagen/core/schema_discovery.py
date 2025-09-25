"""
Schema discovery module.
Automatically discovers database structure, relationships, and constraints.
"""

import structlog
from typing import Dict, List, Tuple, Optional, Set
from collections import defaultdict, OrderedDict
from dataclasses import dataclass

from ..database.connection import DatabaseConnection
from ..utils.exceptions import SchemaDiscoveryError

logger = structlog.get_logger(__name__)


@dataclass
class ColumnInfo:
    """Information about a database column."""
    name: str
    data_type: str
    max_length: Optional[int]
    is_nullable: bool
    default_value: Optional[str]
    numeric_precision: Optional[int]
    numeric_scale: Optional[int]
    is_identity: bool = False
    is_computed: bool = False


@dataclass
class ForeignKeyInfo:
    """Information about a foreign key relationship."""
    column_name: str
    referenced_table: str
    referenced_column: str
    constraint_name: str
    delete_rule: str
    update_rule: str


@dataclass
class TableInfo:
    """Complete information about a database table."""
    schema_name: str
    table_name: str
    full_name: str
    columns: List[ColumnInfo]
    primary_keys: List[str]
    foreign_keys: List[ForeignKeyInfo]
    identity_column: Optional[str]
    current_row_count: int


class SchemaDiscovery:
    """Discovers and analyzes database schema structure."""
    
    def __init__(self, db_connection: DatabaseConnection):
        """
        Initialize schema discovery.
        
        Args:
            db_connection: Database connection instance
        """
        self.db = db_connection
        self.tables: Dict[str, TableInfo] = {}
        self.foreign_key_map: Dict[str, List[ForeignKeyInfo]] = defaultdict(list)
        self.dependency_graph: Dict[str, Set[str]] = defaultdict(set)
        self.generation_order: List[str] = []
        
        logger.info("Schema discovery initialized")
    
    def discover_all(self) -> Dict[str, TableInfo]:
        """
        Discover complete database schema.
        
        Returns:
            Dictionary mapping table names to TableInfo objects
        """
        logger.info("Starting comprehensive schema discovery...")
        
        try:
            # Discover all tables
            self._discover_tables()
            
            # Discover columns for each table
            self._discover_columns()
            
            # Discover primary keys
            self._discover_primary_keys()
            
            # Discover foreign keys
            self._discover_foreign_keys()
            
            # Discover identity columns
            self._discover_identity_columns()
            
            # Get current row counts
            self._get_row_counts()
            
            # Build dependency graph
            self._build_dependency_graph()
            
            # Determine generation order
            self._determine_generation_order()
            
            logger.info("Schema discovery completed", 
                       table_count=len(self.tables),
                       foreign_key_count=sum(len(fks) for fks in self.foreign_key_map.values()))
            
            return self.tables
            
        except Exception as e:
            error_msg = f"Schema discovery failed: {str(e)}"
            logger.error("Schema discovery failed", error=str(e))
            raise SchemaDiscoveryError(error_msg) from e
    
    def _discover_tables(self) -> None:
        """Discover all user tables in the database."""
        logger.debug("Discovering tables...")
        
        query = """
        SELECT 
            s.name AS schema_name,
            t.name AS table_name,
            s.name + '.' + t.name AS full_name
        FROM sys.tables t
        INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
        WHERE t.is_ms_shipped = 0
        ORDER BY s.name, t.name
        """
        
        results = self.db.execute_query(query)
        
        for schema_name, table_name, full_name in results:
            self.tables[full_name] = TableInfo(
                schema_name=schema_name,
                table_name=table_name,
                full_name=full_name,
                columns=[],
                primary_keys=[],
                foreign_keys=[],
                identity_column=None,
                current_row_count=0
            )
        
        logger.debug("Tables discovered", count=len(self.tables))
    
    def _discover_columns(self) -> None:
        """Discover column information for all tables."""
        logger.debug("Discovering columns...")
        
        query = """
        SELECT 
            TABLE_SCHEMA,
            TABLE_NAME,
            COLUMN_NAME,
            DATA_TYPE,
            CHARACTER_MAXIMUM_LENGTH,
            CASE WHEN IS_NULLABLE = 'YES' THEN 1 ELSE 0 END as IS_NULLABLE,
            COLUMN_DEFAULT,
            NUMERIC_PRECISION,
            NUMERIC_SCALE,
            COLUMNPROPERTY(OBJECT_ID(TABLE_SCHEMA + '.' + TABLE_NAME), COLUMN_NAME, 'IsComputed') as IS_COMPUTED
        FROM INFORMATION_SCHEMA.COLUMNS
        ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION
        """
        
        results = self.db.execute_query(query)
        
        for row in results:
            (schema, table, col_name, data_type, max_length, 
             is_nullable, default_value, precision, scale, is_computed) = row
            
            full_table_name = f"{schema}.{table}"
            
            if full_table_name in self.tables:
                column_info = ColumnInfo(
                    name=col_name,
                    data_type=data_type,
                    max_length=max_length,
                    is_nullable=bool(is_nullable),
                    default_value=default_value,
                    numeric_precision=precision,
                    numeric_scale=scale,
                    is_computed=bool(is_computed)
                )
                
                self.tables[full_table_name].columns.append(column_info)
        
        total_columns = sum(len(table.columns) for table in self.tables.values())
        logger.debug("Columns discovered", count=total_columns)
    
    def _discover_primary_keys(self) -> None:
        """Discover primary key information for all tables."""
        logger.debug("Discovering primary keys...")
        
        query = """
        SELECT 
            s.name AS schema_name,
            t.name AS table_name,
            c.name AS column_name
        FROM sys.tables t
        INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
        INNER JOIN sys.indexes i ON t.object_id = i.object_id
        INNER JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
        INNER JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
        WHERE i.is_primary_key = 1
        ORDER BY s.name, t.name, ic.key_ordinal
        """
        
        results = self.db.execute_query(query)
        
        for schema_name, table_name, column_name in results:
            full_table_name = f"{schema_name}.{table_name}"
            if full_table_name in self.tables:
                self.tables[full_table_name].primary_keys.append(column_name)
        
        pk_count = sum(len(table.primary_keys) for table in self.tables.values())
        logger.debug("Primary keys discovered", count=pk_count)
    
    def _discover_foreign_keys(self) -> None:
        """Discover foreign key relationships."""
        logger.debug("Discovering foreign keys...")
        
        query = """
        SELECT 
            OBJECT_SCHEMA_NAME(fk.parent_object_id) AS parent_schema,
            OBJECT_NAME(fk.parent_object_id) AS parent_table,
            COL_NAME(fkc.parent_object_id, fkc.parent_column_id) AS parent_column,
            OBJECT_SCHEMA_NAME(fk.referenced_object_id) AS referenced_schema,
            OBJECT_NAME(fk.referenced_object_id) AS referenced_table,
            COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id) AS referenced_column,
            fk.name AS constraint_name,
            fk.delete_referential_action_desc AS delete_rule,
            fk.update_referential_action_desc AS update_rule
        FROM sys.foreign_keys fk
        INNER JOIN sys.foreign_key_columns fkc ON fk.object_id = fkc.constraint_object_id
        ORDER BY parent_schema, parent_table, parent_column
        """
        
        results = self.db.execute_query(query)
        
        for row in results:
            (parent_schema, parent_table, parent_column,
             ref_schema, ref_table, ref_column,
             constraint_name, delete_rule, update_rule) = row
            
            parent_full_name = f"{parent_schema}.{parent_table}"
            ref_full_name = f"{ref_schema}.{ref_table}"
            
            if parent_full_name in self.tables:
                fk_info = ForeignKeyInfo(
                    column_name=parent_column,
                    referenced_table=ref_full_name,
                    referenced_column=ref_column,
                    constraint_name=constraint_name,
                    delete_rule=delete_rule,
                    update_rule=update_rule
                )
                
                self.tables[parent_full_name].foreign_keys.append(fk_info)
                self.foreign_key_map[parent_full_name].append(fk_info)
        
        fk_count = sum(len(fks) for fks in self.foreign_key_map.values())
        logger.debug("Foreign keys discovered", count=fk_count)
    
    def _discover_identity_columns(self) -> None:
        """Discover identity columns for all tables."""
        logger.debug("Discovering identity columns...")
        
        query = """
        SELECT 
            OBJECT_SCHEMA_NAME(object_id) AS schema_name,
            OBJECT_NAME(object_id) AS table_name,
            name AS column_name
        FROM sys.columns
        WHERE is_identity = 1
        """
        
        results = self.db.execute_query(query)
        
        for schema_name, table_name, column_name in results:
            full_table_name = f"{schema_name}.{table_name}"
            if full_table_name in self.tables:
                self.tables[full_table_name].identity_column = column_name
                
                # Mark the column as identity in column info
                for col in self.tables[full_table_name].columns:
                    if col.name == column_name:
                        col.is_identity = True
                        break
        
        identity_count = sum(1 for table in self.tables.values() if table.identity_column)
        logger.debug("Identity columns discovered", count=identity_count)
    
    def _get_row_counts(self) -> None:
        """Get current row counts for all tables."""
        logger.debug("Getting current row counts...")
        
        for table_name, table_info in self.tables.items():
            try:
                count = self.db.get_table_row_count(table_name)
                table_info.current_row_count = count
            except Exception as e:
                logger.warning("Could not get row count", 
                             table=table_name, error=str(e))
                table_info.current_row_count = 0
    
    def _build_dependency_graph(self) -> None:
        """Build dependency graph based on foreign key relationships."""
        logger.debug("Building dependency graph...")
        
        for table_name, foreign_keys in self.foreign_key_map.items():
            for fk in foreign_keys:
                ref_table = fk.referenced_table
                # Skip self-references for dependency ordering
                if ref_table != table_name and ref_table in self.tables:
                    self.dependency_graph[table_name].add(ref_table)
        
        logger.debug("Dependency graph built", 
                    dependencies=len([t for t, deps in self.dependency_graph.items() if deps]))
    
    def _determine_generation_order(self) -> None:
        """Determine table generation order using topological sort."""
        logger.debug("Determining generation order...")
        
        # Kahn's algorithm for topological sorting
        in_degree = defaultdict(int)
        all_tables = set(self.tables.keys())
        
        # Calculate in-degrees
        for table in all_tables:
            in_degree[table] = 0
        
        for table, dependencies in self.dependency_graph.items():
            for dep in dependencies:
                in_degree[table] += 1
        
        # Find tables with no dependencies
        queue = [table for table in all_tables if in_degree[table] == 0]
        order = []
        
        while queue:
            # Sort queue for consistent ordering
            queue.sort()
            current = queue.pop(0)
            order.append(current)
            
            # Remove edges from current table
            for table, dependencies in self.dependency_graph.items():
                if current in dependencies:
                    in_degree[table] -= 1
                    if in_degree[table] == 0:
                        queue.append(table)
        
        # Handle circular dependencies
        remaining = all_tables - set(order)
        if remaining:
            logger.warning("Circular dependencies detected", 
                         tables=list(remaining))
            order.extend(sorted(remaining))
        
        self.generation_order = order
        logger.debug("Generation order determined", 
                    order=self.generation_order[:5])  # Show first 5
    
    def get_generation_order(self) -> List[str]:
        """Get the recommended order for data generation."""
        return self.generation_order.copy()
    
    def get_table_info(self, table_name: str) -> Optional[TableInfo]:
        """Get detailed information about a specific table."""
        return self.tables.get(table_name)
    
    def get_foreign_key_references(self, table_name: str, column_name: str) -> Optional[Tuple[str, str]]:
        """
        Get foreign key reference for a specific column.
        
        Returns:
            Tuple of (referenced_table, referenced_column) or None
        """
        if table_name in self.foreign_key_map:
            for fk in self.foreign_key_map[table_name]:
                if fk.column_name == column_name:
                    return (fk.referenced_table, fk.referenced_column)
        return None
    
    def print_schema_summary(self) -> None:
        """Print a comprehensive summary of discovered schema."""
        print("=" * 80)
        print("DATABASE SCHEMA SUMMARY")
        print("=" * 80)
        
        print(f"\nTables discovered: {len(self.tables)}")
        print(f"Total foreign key relationships: {sum(len(fks) for fks in self.foreign_key_map.values())}")
        
        print(f"\nGeneration order (first 10):")
        for i, table in enumerate(self.generation_order[:10], 1):
            row_count = self.tables[table].current_row_count
            print(f"  {i:2d}. {table:<30} (current rows: {row_count:,})")
        
        if len(self.generation_order) > 10:
            print(f"  ... and {len(self.generation_order) - 10} more tables")
        
        print(f"\nTables with foreign keys:")
        for table_name, fks in self.foreign_key_map.items():
            if fks:
                print(f"\n  {table_name}:")
                for fk in fks:
                    print(f"    {fk.column_name} -> {fk.referenced_table}.{fk.referenced_column}")
        
        print("=" * 80)
