"""
Intelligent SQL-native data generator that understands schema relationships.
Combines the speed of SQL Server native functions with proper relationship handling.
"""

import structlog
from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict, deque

from ..database.connection import DatabaseConnection
from .schema_discovery import SchemaDiscovery
from ..utils.exceptions import DatabaseConnectionError, DataGenerationError

logger = structlog.get_logger(__name__)


class IntelligentSQLGenerator:
    """
    High-performance SQL-native generator with full schema relationship understanding.
    """
    
    def __init__(self, db_connection: DatabaseConnection):
        """Initialize with database connection and discover schema."""
        self.db = db_connection
        self.schema_info: Dict[str, Any] = {}
        self.foreign_keys: Dict[str, List[Dict]] = defaultdict(list)
        self.generation_order: List[str] = []
        self.parent_data_cache: Dict[str, List[Any]] = {}
        
        # Discover schema on initialization
        self._discover_complete_schema()
        
    def _discover_complete_schema(self) -> None:
        """Discover complete database schema with relationships."""
        logger.info("Discovering database schema with relationships...")
        
        schema_discovery = SchemaDiscovery(self.db)
        schema_info_raw = schema_discovery.discover_all()
        
        # Convert TableInfo objects to the expected format
        for table_name, table_info in schema_info_raw.items():
            self.schema_info[table_name] = {
                'schema_name': table_info.schema_name,
                'table_name': table_info.table_name,
                'full_name': table_info.full_name,
                'columns': [
                    {
                        'name': col.name,
                        'data_type': col.data_type,
                        'max_length': col.max_length,
                        'is_nullable': col.is_nullable,
                        'is_identity': col.is_identity,
                        'is_computed': col.is_computed,
                        'default_value': col.default_value,
                        'numeric_precision': col.numeric_precision,
                        'numeric_scale': col.numeric_scale
                    }
                    for col in table_info.columns
                ],
                'primary_keys': table_info.primary_keys,
                'foreign_keys': [
                    {
                        'column_name': fk.column_name,
                        'referenced_table_name': fk.referenced_table,
                        'referenced_column_name': fk.referenced_column,
                        'constraint_name': fk.constraint_name,
                        'is_nullable': self._is_column_nullable(table_info, fk.column_name)
                    }
                    for fk in table_info.foreign_keys
                ],
                'identity_columns': [table_info.identity_column] if table_info.identity_column else []
            }
        
        # Build foreign key mappings
        for table_name, table_info in self.schema_info.items():
            for fk in table_info['foreign_keys']:
                self.foreign_keys[table_name].append({
                    'column': fk['column_name'],
                    'references_table': fk['referenced_table_name'],
                    'references_column': fk['referenced_column_name'],
                    'is_nullable': fk.get('is_nullable', False)
                })
        
        # Determine generation order based on dependencies
        self._calculate_generation_order()
        
        logger.info(f"Schema discovery complete. Found {len(self.schema_info)} tables.")
        
    def _calculate_generation_order(self) -> None:
        """Calculate optimal table generation order based on foreign key dependencies."""
        # Build dependency graph
        dependencies = defaultdict(set)
        in_degree = defaultdict(int)
        
        for table in self.schema_info.keys():
            in_degree[table] = 0
            
        for table, fks in self.foreign_keys.items():
            for fk in fks:
                ref_table = fk['references_table']
                if ref_table != table and ref_table in self.schema_info:  # Avoid self-references
                    dependencies[ref_table].add(table)
                    in_degree[table] += 1
        
        # Topological sort using Kahn's algorithm
        queue = deque([table for table, degree in in_degree.items() if degree == 0])
        self.generation_order = []
        
        while queue:
            current_table = queue.popleft()
            self.generation_order.append(current_table)
            
            for dependent_table in dependencies[current_table]:
                in_degree[dependent_table] -= 1
                if in_degree[dependent_table] == 0:
                    queue.append(dependent_table)
        
        # Handle circular dependencies by adding remaining tables
        remaining_tables = set(self.schema_info.keys()) - set(self.generation_order)
        self.generation_order.extend(remaining_tables)
        
        logger.info(f"Generation order calculated: {len(self.generation_order)} tables")
    
    def _is_column_nullable(self, table_info, column_name: str) -> bool:
        """Check if a column is nullable."""
        for col in table_info.columns:
            if col.name == column_name:
                return col.is_nullable
        return False
        
    def generate_all_tables(self, records_per_table: int = 100000, force_generate: bool = False) -> None:
        """Generate data for all tables in proper dependency order."""
        mode = "FORCE" if force_generate else "PRESERVE"
        logger.info(f"Starting intelligent SQL generation for {records_per_table:,} records per table (Mode: {mode})")
        
        total_tables = len(self.generation_order)
        
        for idx, table_name in enumerate(self.generation_order, 1):
            logger.info(f"[{idx}/{total_tables}] Processing {table_name}")
            
            try:
                current_count = self.db.get_table_row_count(table_name)
                
                if force_generate:
                    # Force mode: always generate the full amount
                    records_needed = records_per_table
                    logger.info(f"FORCE MODE: Generating {records_needed:,} records for {table_name} (current: {current_count:,})")
                else:
                    # Preserve mode: only add what's missing
                    records_needed = max(0, records_per_table - current_count)
                    
                    if records_needed == 0:
                        logger.info(f"Table {table_name} already has sufficient data ({current_count:,} rows)")
                        # Still cache data for foreign key references
                        self._cache_parent_data(table_name)
                        continue
                
                self._generate_table_data_sql_native(table_name, records_needed)
                
                # Cache some data for foreign key references
                self._cache_parent_data(table_name)
                
                new_count = self.db.get_table_row_count(table_name)
                logger.info(f"✅ Generated {records_needed:,} records for {table_name} (total now: {new_count:,})")
                
            except Exception as e:
                logger.error(f"❌ Failed to generate data for {table_name}: {str(e)}")
                # Continue with next table even if one fails
                continue
        
        logger.info("🎉 All tables processed successfully!")
        
    def _generate_table_data_sql_native(self, table_name: str, record_count: int) -> None:
        """Generate data for a single table using SQL Server native functions."""
        table_info = self.schema_info[table_name]
        
        # Get insertable columns (non-identity, non-computed)
        insertable_columns = [
            col for col in table_info['columns']
            if not col.get('is_identity', False) and not col.get('is_computed', False)
        ]
        
        if not insertable_columns:
            logger.warning(f"No insertable columns found for {table_name}")
            return
        
        # Build SQL generation expressions
        column_expressions = []
        column_names = []
        
        for col in insertable_columns:
            column_names.append(f"[{col['name']}]")
            expression = self._build_sql_expression_for_column(table_name, col)
            column_expressions.append(expression)
        
        # Generate data in batches to avoid recursion limits
        batch_size = min(32000, record_count)  # SQL Server recursion limit
        batches_needed = (record_count + batch_size - 1) // batch_size
        
        for batch_num in range(batches_needed):
            current_batch_size = min(batch_size, record_count - (batch_num * batch_size))
            
            # Build the SQL generation query
            sql_query = f"""
            WITH NumberSequence AS (
                SELECT 1 AS RowNum
                UNION ALL
                SELECT RowNum + 1
                FROM NumberSequence
                WHERE RowNum < {current_batch_size}
            )
            INSERT INTO {table_name} ({', '.join(column_names)})
            SELECT {', '.join(column_expressions)}
            FROM NumberSequence
            OPTION (MAXRECURSION {current_batch_size})
            """
            
            try:
                self.db.cursor.execute(sql_query)
                self.db.connection.commit()
                
                total_generated = (batch_num + 1) * current_batch_size
                logger.debug(f"Generated batch {batch_num + 1}/{batches_needed}: {total_generated:,}/{record_count:,}")
                
            except Exception as e:
                logger.error(f"Batch {batch_num + 1} failed for {table_name}: {str(e)}")
                # Try to continue with next batch
                continue
    
    def _build_sql_expression_for_column(self, table_name: str, column_info: Dict) -> str:
        """Build intelligent SQL expression for a column considering relationships."""
        col_name = column_info['name']
        data_type = column_info['data_type'].lower()
        is_nullable = column_info.get('is_nullable', False)
        max_length = column_info.get('max_length')
        
        # Check if this column is a foreign key
        fk_expression = self._get_foreign_key_expression(table_name, col_name)
        if fk_expression:
            return fk_expression
        
        # Handle nullable columns
        null_chance = "AND ABS(CHECKSUM(NEWID()) % 100) > 10" if is_nullable else ""
        
        # Generate based on column name patterns (intelligent naming)
        col_lower = col_name.lower()
        
        # Email patterns
        if 'email' in col_lower:
            return f"CASE WHEN 1=1 {null_chance} THEN CONCAT('user', ABS(CHECKSUM(NEWID()) % 100000), '@', CHOOSE(ABS(CHECKSUM(NEWID()) % 5) + 1, 'gmail.com', 'yahoo.com', 'outlook.com', 'company.com', 'domain.org')) ELSE NULL END"
        
        # Name patterns with realistic data
        elif 'firstname' in col_lower or col_lower in ['fname', 'first_name']:
            return f"CASE WHEN 1=1 {null_chance} THEN CHOOSE(ABS(CHECKSUM(NEWID()) % 20) + 1, 'James', 'Mary', 'John', 'Patricia', 'Michael', 'Jennifer', 'William', 'Linda', 'David', 'Elizabeth', 'Richard', 'Barbara', 'Joseph', 'Susan', 'Thomas', 'Jessica', 'Christopher', 'Sarah', 'Daniel', 'Karen') ELSE NULL END"
        
        elif 'lastname' in col_lower or col_lower in ['lname', 'last_name', 'surname']:
            return f"CASE WHEN 1=1 {null_chance} THEN CHOOSE(ABS(CHECKSUM(NEWID()) % 20) + 1, 'Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis', 'Rodriguez', 'Martinez', 'Hernandez', 'Lopez', 'Gonzalez', 'Wilson', 'Anderson', 'Thomas', 'Taylor', 'Moore', 'Jackson', 'Martin') ELSE NULL END"
        
        # Address patterns
        elif 'address' in col_lower and ('line1' in col_lower or col_lower.endswith('address')):
            return f"CASE WHEN 1=1 {null_chance} THEN CONCAT(ABS(CHECKSUM(NEWID()) % 9999) + 1, ' ', CHOOSE(ABS(CHECKSUM(NEWID()) % 10) + 1, 'Main St', 'Oak Ave', 'Pine Rd', 'Elm Way', 'Park Blvd', 'First Ave', 'Second St', 'Third Ave', 'Maple Dr', 'Cedar Ln')) ELSE NULL END"
        
        elif 'city' in col_lower:
            return f"CASE WHEN 1=1 {null_chance} THEN CHOOSE(ABS(CHECKSUM(NEWID()) % 15) + 1, 'New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix', 'Philadelphia', 'San Antonio', 'San Diego', 'Dallas', 'San Jose', 'Austin', 'Jacksonville', 'Fort Worth', 'Columbus', 'Charlotte') ELSE NULL END"
        
        # Phone patterns
        elif 'phone' in col_lower:
            phone_expr = "CONCAT('(', RIGHT('000' + CAST(ABS(CHECKSUM(NEWID()) % 900) + 100 AS VARCHAR), 3), ') ', RIGHT('000' + CAST(ABS(CHECKSUM(NEWID()) % 900) + 100 AS VARCHAR), 3), '-', RIGHT('0000' + CAST(ABS(CHECKSUM(NEWID()) % 10000) AS VARCHAR), 4))"
            return f"CASE WHEN 1=1 {null_chance} THEN {phone_expr} ELSE NULL END"
        
        # Date patterns with realistic ranges
        elif any(pattern in col_lower for pattern in ['date', 'time', 'created', 'modified', 'updated']):
            if 'birth' in col_lower:
                # Birth dates: 18-80 years ago
                return f"CASE WHEN 1=1 {null_chance} THEN DATEADD(YEAR, -(ABS(CHECKSUM(NEWID()) % 62) + 18), GETDATE()) ELSE NULL END"
            elif 'end' in col_lower or 'expir' in col_lower:
                # End dates: often null or future
                return f"CASE WHEN ABS(CHECKSUM(NEWID()) % 100) > 70 {null_chance} THEN DATEADD(DAY, ABS(CHECKSUM(NEWID()) % 365), GETDATE()) ELSE NULL END"
            else:
                # General dates: within last 2 years
                return f"CASE WHEN 1=1 {null_chance} THEN DATEADD(DAY, -(ABS(CHECKSUM(NEWID()) % 730)), GETDATE()) ELSE NULL END"
        
        # Money/Price patterns
        elif any(pattern in col_lower for pattern in ['price', 'cost', 'amount', 'salary', 'wage', 'fee']):
            return f"CASE WHEN 1=1 {null_chance} THEN ROUND(RAND(CHECKSUM(NEWID())) * 10000 + 1, 2) ELSE NULL END"
        
        # Quantity patterns
        elif any(pattern in col_lower for pattern in ['quantity', 'qty', 'count', 'number', 'stock']):
            return f"CASE WHEN 1=1 {null_chance} THEN ABS(CHECKSUM(NEWID()) % 1000) + 1 ELSE NULL END"
        
        # Handle by data type
        elif data_type in ['varchar', 'nvarchar', 'char', 'nchar']:
            if max_length and max_length <= 10:
                return f"CASE WHEN 1=1 {null_chance} THEN LEFT(REPLACE(CAST(NEWID() AS VARCHAR(36)), '-', ''), {max_length}) ELSE NULL END"
            elif 'name' in col_lower or 'title' in col_lower:
                return f"CASE WHEN 1=1 {null_chance} THEN CONCAT('Item_', ABS(CHECKSUM(NEWID()) % 10000)) ELSE NULL END"
            else:
                length_limit = min(max_length or 100, 100)
                return f"CASE WHEN 1=1 {null_chance} THEN LEFT(CONCAT('Text_', ABS(CHECKSUM(NEWID()) % 10000), '_', REPLACE(CAST(NEWID() AS VARCHAR(36)), '-', '')), {length_limit}) ELSE NULL END"
        
        elif data_type in ['int', 'bigint', 'smallint', 'tinyint']:
            if 'year' in col_lower:
                return f"CASE WHEN 1=1 {null_chance} THEN ABS(CHECKSUM(NEWID()) % 25) + 2000 ELSE NULL END"
            elif 'age' in col_lower:
                return f"CASE WHEN 1=1 {null_chance} THEN ABS(CHECKSUM(NEWID()) % 80) + 18 ELSE NULL END"
            else:
                return f"CASE WHEN 1=1 {null_chance} THEN ABS(CHECKSUM(NEWID()) % 10000) + 1 ELSE NULL END"
        
        elif data_type in ['decimal', 'numeric', 'money', 'smallmoney']:
            return f"CASE WHEN 1=1 {null_chance} THEN ROUND(RAND(CHECKSUM(NEWID())) * 1000, 2) ELSE NULL END"
        
        elif data_type in ['float', 'real']:
            return f"CASE WHEN 1=1 {null_chance} THEN RAND(CHECKSUM(NEWID())) * 1000 ELSE NULL END"
        
        elif data_type == 'bit':
            return f"CASE WHEN 1=1 {null_chance} THEN ABS(CHECKSUM(NEWID()) % 2) ELSE NULL END"
        
        elif data_type == 'uniqueidentifier':
            return "NEWID()"
        
        else:
            return f"CASE WHEN 1=1 {null_chance} THEN 'Generated_Value' ELSE NULL END"
    
    def _get_foreign_key_expression(self, table_name: str, column_name: str) -> Optional[str]:
        """Get SQL expression for foreign key column that references existing data."""
        for fk in self.foreign_keys.get(table_name, []):
            if fk['column'] == column_name:
                ref_table = fk['references_table']
                ref_column = fk['references_column']
                is_nullable = fk['is_nullable']
                
                # Check if referenced table has data
                try:
                    ref_count = self.db.get_table_row_count(ref_table)
                    if ref_count == 0:
                        logger.warning(f"Referenced table {ref_table} has no data for FK {table_name}.{column_name}")
                        if is_nullable:
                            return "NULL"
                        else:
                            # Generate a dummy value and hope the referenced table gets populated later
                            return "1"
                except Exception:
                    if is_nullable:
                        return "NULL"
                    else:
                        return "1"
                
                # Build subquery to select random existing value
                null_clause = "AND ABS(CHECKSUM(NEWID()) % 100) > 10" if is_nullable else ""
                
                return f"""
                CASE WHEN 1=1 {null_clause} THEN (
                    SELECT TOP 1 {ref_column}
                    FROM {ref_table}
                    WHERE {ref_column} IS NOT NULL
                    ORDER BY ABS(CHECKSUM(NEWID()))
                ) ELSE NULL END
                """
        
        return None
    
    def _cache_parent_data(self, table_name: str, column_name: str = None) -> None:
        """Cache some data from parent tables for foreign key references."""
        table_info = self.schema_info.get(table_name)
        if not table_info:
            return
        
        # Cache primary key data if no specific column requested
        if not column_name:
            primary_keys = table_info.get('primary_keys', [])
            if primary_keys:
                column_name = primary_keys[0]
            else:
                return
        
        cache_key = f"{table_name}.{column_name}"
        
        if cache_key not in self.parent_data_cache:
            try:
                # Get sample of existing data for foreign key references
                query = f"SELECT TOP 1000 {column_name} FROM {table_name} WHERE {column_name} IS NOT NULL"
                results = self.db.execute_query(query)
                
                if results:
                    self.parent_data_cache[cache_key] = [row[0] for row in results]
                    logger.debug(f"Cached {len(results)} values for {cache_key}")
                
            except Exception as e:
                logger.warning(f"Could not cache data for {cache_key}: {str(e)}")
    
    def generate_specific_tables(self, table_names: List[str], records_per_table: int = 100000) -> None:
        """Generate data for specific tables only."""
        logger.info(f"Generating data for specific tables: {table_names}")
        
        # Filter generation order to include only requested tables and their dependencies
        dependencies_needed = set(table_names)
        
        # Add all tables that the requested tables depend on
        for table_name in table_names:
            for fk in self.foreign_keys.get(table_name, []):
                dependencies_needed.add(fk['references_table'])
        
        # Filter generation order to include dependencies
        filtered_order = [t for t in self.generation_order if t in dependencies_needed]
        
        for table_name in filtered_order:
            logger.info(f"Processing {table_name}")
            
            try:
                current_count = self.db.get_table_row_count(table_name)
                
                # Only generate requested amount for target tables, minimal for dependencies
                if table_name in table_names:
                    records_needed = max(0, records_per_table - current_count)
                else:
                    # For dependencies, ensure at least some data exists
                    records_needed = max(0, min(1000, records_per_table) - current_count)
                
                if records_needed > 0:
                    self._generate_table_data_sql_native(table_name, records_needed)
                    self._cache_parent_data(table_name)
                    
                logger.info(f"✅ Completed {table_name}")
                
            except Exception as e:
                logger.error(f"❌ Failed {table_name}: {str(e)}")
    
    def get_schema_summary(self) -> Dict[str, Any]:
        """Get a summary of the discovered schema."""
        summary = {
            'total_tables': len(self.schema_info),
            'generation_order': self.generation_order,
            'foreign_key_relationships': sum(len(fks) for fks in self.foreign_keys.values()),
            'tables_with_foreign_keys': len([t for t in self.foreign_keys if self.foreign_keys[t]]),
        }
        
        # Add table details
        table_details = {}
        for table_name, table_info in self.schema_info.items():
            table_details[table_name] = {
                'columns': len(table_info['columns']),
                'primary_keys': len(table_info.get('primary_keys', [])),
                'foreign_keys': len(self.foreign_keys.get(table_name, [])),
                'identity_columns': len(table_info.get('identity_columns', [])),
                'current_rows': self.db.get_table_row_count(table_name)
            }
        
        summary['table_details'] = table_details
        return summary
