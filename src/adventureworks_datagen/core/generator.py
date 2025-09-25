"""
Main data generator module.
Orchestrates schema discovery, data generation, and database operations.
"""

import structlog
from typing import Dict, List, Optional, Tuple
import time
from tqdm import tqdm

from ..database.connection import DatabaseConnection
from ..core.schema_discovery import SchemaDiscovery, TableInfo
from ..core.data_factory import DataFactory
from ..utils.exceptions import DataGenerationError

logger = structlog.get_logger(__name__)


class DataGenerator:
    """Main orchestrator for synthetic data generation."""
    
    def __init__(self, 
                 db_connection: DatabaseConnection,
                 batch_size: int = 1000,
                 null_probability: float = 0.05,
                 preserve_existing: bool = True,
                 show_progress: bool = True):
        """
        Initialize data generator.
        
        Args:
            db_connection: Database connection instance
            batch_size: Number of records to insert per batch
            null_probability: Probability of generating NULL values
            preserve_existing: Whether to preserve existing data
            show_progress: Whether to show progress bars
        """
        self.db = db_connection
        self.batch_size = batch_size
        self.preserve_existing = preserve_existing
        self.show_progress = show_progress
        
        # Initialize components
        self.schema_discovery = SchemaDiscovery(db_connection)
        self.data_factory = DataFactory(null_probability=null_probability)
        
        # State tracking
        self.tables: Dict[str, TableInfo] = {}
        self.generation_order: List[str] = []
        self.foreign_key_cache: Dict[str, List] = {}
        self.stats = {
            'tables_processed': 0,
            'total_records_generated': 0,
            'total_time': 0,
            'errors': []
        }
        
        logger.info("Data generator initialized", 
                   batch_size=batch_size, 
                   preserve_existing=preserve_existing)
    
    def discover_schema(self) -> Dict[str, TableInfo]:
        """
        Discover database schema and relationships.
        
        Returns:
            Dictionary of table information
        """
        logger.info("Starting schema discovery...")
        start_time = time.time()
        
        try:
            self.tables = self.schema_discovery.discover_all()
            self.generation_order = self.schema_discovery.get_generation_order()
            
            discovery_time = time.time() - start_time
            logger.info("Schema discovery completed", 
                       table_count=len(self.tables),
                       discovery_time=f"{discovery_time:.2f}s")
            
            return self.tables
            
        except Exception as e:
            error_msg = f"Schema discovery failed: {str(e)}"
            logger.error("Schema discovery failed", error=str(e))
            raise DataGenerationError(error_msg) from e
    
    def generate_all_tables(self, target_records_per_table: int = 100000) -> Dict[str, Dict]:
        """
        Generate data for all tables in dependency order.
        
        Args:
            target_records_per_table: Target number of records per table
            
        Returns:
            Dictionary containing generation statistics per table
        """
        if not self.tables:
            self.discover_schema()
        
        logger.info("Starting data generation for all tables", 
                   target_records=target_records_per_table,
                   table_count=len(self.tables))
        
        overall_start = time.time()
        results = {}
        
        # Create overall progress bar
        if self.show_progress:
            table_progress = tqdm(self.generation_order, 
                                desc="Processing Tables", 
                                unit="table",
                                position=0)
        else:
            table_progress = self.generation_order
        
        for table_name in table_progress:
            if self.show_progress:
                table_progress.set_description(f"Processing {table_name}")
            
            try:
                table_stats = self.generate_table_data(table_name, target_records_per_table)
                results[table_name] = table_stats
                self.stats['tables_processed'] += 1
                self.stats['total_records_generated'] += table_stats.get('records_generated', 0)
                
                logger.info("Table processing completed", 
                           table=table_name,
                           records_generated=table_stats.get('records_generated', 0),
                           time_taken=table_stats.get('time_taken', 0))
                
            except Exception as e:
                error_info = {
                    'table': table_name,
                    'error': str(e),
                    'timestamp': time.time()
                }
                self.stats['errors'].append(error_info)
                results[table_name] = {'error': str(e)}
                
                logger.error("Table processing failed", 
                           table=table_name, error=str(e))
                continue
        
        if self.show_progress:
            table_progress.close()
        
        self.stats['total_time'] = time.time() - overall_start
        
        logger.info("Data generation completed", 
                   tables_processed=self.stats['tables_processed'],
                   total_records=self.stats['total_records_generated'],
                   total_time=f"{self.stats['total_time']:.2f}s",
                   errors=len(self.stats['errors']))
        
        return results
    
    def generate_table_data(self, table_name: str, target_records: int) -> Dict:
        """
        Generate data for a specific table.
        
        Args:
            table_name: Name of table to generate data for
            target_records: Target number of records to generate
            
        Returns:
            Dictionary containing generation statistics
        """
        if table_name not in self.tables:
            raise DataGenerationError(f"Table {table_name} not found in schema")
        
        table_info = self.tables[table_name]
        current_count = table_info.current_row_count
        
        # Calculate records to generate
        if self.preserve_existing:
            records_to_generate = max(0, target_records - current_count)
        else:
            records_to_generate = target_records
        
        if records_to_generate == 0:
            logger.info("Table already has sufficient data", 
                       table=table_name, current_count=current_count)
            return {
                'records_generated': 0,
                'current_count': current_count,
                'target_count': target_records,
                'time_taken': 0,
                'status': 'skipped'
            }
        
        logger.info("Generating table data", 
                   table=table_name,
                   current_count=current_count,
                   target_records=target_records,
                   to_generate=records_to_generate)
        
        start_time = time.time()
        
        try:
            # Prepare insertable columns (exclude identity and computed)
            insertable_columns = [
                col for col in table_info.columns 
                if not col.is_identity and not col.is_computed
            ]
            
            if not insertable_columns:
                logger.warning("No insertable columns found", table=table_name)
                return {
                    'records_generated': 0,
                    'error': 'No insertable columns',
                    'time_taken': 0,
                    'status': 'error'
                }
            
            # Pre-cache foreign key values
            self._cache_foreign_key_values(table_name, table_info)
            
            # Generate and insert data in batches
            total_inserted = 0
            
            # Create progress bar for this table
            if self.show_progress:
                record_progress = tqdm(range(0, records_to_generate, self.batch_size),
                                     desc=f"  {table_name}",
                                     unit="batch",
                                     position=1,
                                     leave=False)
            else:
                record_progress = range(0, records_to_generate, self.batch_size)
            
            for batch_start in record_progress:
                batch_size = min(self.batch_size, records_to_generate - batch_start)
                
                # Generate batch data
                batch_data = self._generate_batch_with_foreign_keys(
                    table_name, table_info, insertable_columns, batch_size
                )
                
                # Insert batch
                if batch_data:
                    inserted_count = self._insert_batch(table_name, insertable_columns, batch_data)
                    total_inserted += inserted_count
                    
                    if self.show_progress:
                        record_progress.set_postfix({
                            'inserted': f"{total_inserted:,}/{records_to_generate:,}"
                        })
            
            if self.show_progress:
                record_progress.close()
            
            generation_time = time.time() - start_time
            
            return {
                'records_generated': total_inserted,
                'current_count': current_count,
                'target_count': target_records,
                'time_taken': generation_time,
                'status': 'completed'
            }
            
        except Exception as e:
            generation_time = time.time() - start_time
            error_msg = f"Failed to generate data for table {table_name}: {str(e)}"
            logger.error("Table data generation failed", 
                        table=table_name, error=str(e))
            
            return {
                'records_generated': 0,
                'error': error_msg,
                'time_taken': generation_time,
                'status': 'error'
            }
    
    def _cache_foreign_key_values(self, table_name: str, table_info: TableInfo) -> None:
        """Cache foreign key values for efficient lookup during generation."""
        logger.debug("Caching foreign key values", table=table_name)
        
        for fk in table_info.foreign_keys:
            cache_key = f"{fk.referenced_table}.{fk.referenced_column}"
            
            # Skip if already cached
            if cache_key in self.foreign_key_cache:
                continue
            
            try:
                # Fetch sample values from referenced table
                query = f"""
                SELECT TOP 1000 {fk.referenced_column} 
                FROM {fk.referenced_table} 
                WHERE {fk.referenced_column} IS NOT NULL
                ORDER BY NEWID()
                """
                
                results = self.db.execute_query(query)
                values = [row[0] for row in results]
                
                if values:
                    self.foreign_key_cache[cache_key] = values
                    logger.debug("Cached foreign key values", 
                               key=cache_key, count=len(values))
                else:
                    logger.warning("No foreign key values found", key=cache_key)
                    
            except Exception as e:
                logger.warning("Failed to cache foreign key values", 
                             key=cache_key, error=str(e))
    
    def _generate_batch_with_foreign_keys(self, 
                                        table_name: str, 
                                        table_info: TableInfo,
                                        columns: List, 
                                        batch_size: int) -> List[Tuple]:
        """Generate batch data with proper foreign key handling."""
        batch_data = []
        
        for _ in range(batch_size):
            row = []
            
            for column in columns:
                # Check if this column is a foreign key
                fk_value = self._get_foreign_key_value(table_info, column.name)
                
                if fk_value is not None:
                    row.append(fk_value)
                else:
                    # Generate synthetic value
                    value = self.data_factory.generate_value(column, table_name)
                    row.append(value)
            
            batch_data.append(tuple(row))
        
        return batch_data
    
    def _get_foreign_key_value(self, table_info: TableInfo, column_name: str) -> Optional[any]:
        """Get a random foreign key value for the specified column."""
        for fk in table_info.foreign_keys:
            if fk.column_name == column_name:
                cache_key = f"{fk.referenced_table}.{fk.referenced_column}"
                
                if cache_key in self.foreign_key_cache and self.foreign_key_cache[cache_key]:
                    return self.data_factory.fake.random_element(self.foreign_key_cache[cache_key])
                else:
                    logger.warning("No cached values for foreign key", 
                                 column=column_name, reference=cache_key)
                    return None
        
        return None
    
    def _insert_batch(self, table_name: str, columns: List, batch_data: List[Tuple]) -> int:
        """Insert a batch of data into the specified table."""
        if not batch_data:
            return 0
        
        # Build INSERT query
        column_names = [col.name for col in columns]
        placeholders = ','.join(['?' for _ in columns])
        
        query = f"""
        INSERT INTO {table_name} ({','.join(column_names)})
        VALUES ({placeholders})
        """
        
        try:
            return self.db.execute_batch(query, batch_data)
        except Exception as e:
            logger.error("Batch insert failed", 
                        table=table_name, 
                        batch_size=len(batch_data),
                        error=str(e))
            raise
    
    def print_generation_summary(self) -> None:
        """Print a comprehensive summary of data generation results."""
        print("=" * 80)
        print("DATA GENERATION SUMMARY")
        print("=" * 80)
        
        print(f"Tables processed: {self.stats['tables_processed']:,}")
        print(f"Total records generated: {self.stats['total_records_generated']:,}")
        print(f"Total time taken: {self.stats['total_time']:.2f} seconds")
        print(f"Average records per second: {self.stats['total_records_generated'] / max(self.stats['total_time'], 1):.0f}")
        
        if self.stats['errors']:
            print(f"\nErrors encountered: {len(self.stats['errors'])}")
            for error in self.stats['errors'][:5]:  # Show first 5 errors
                print(f"  - {error['table']}: {error['error'][:100]}")
            
            if len(self.stats['errors']) > 5:
                print(f"  ... and {len(self.stats['errors']) - 5} more errors")
        
        print("=" * 80)
    
    def get_statistics(self) -> Dict:
        """Get detailed generation statistics."""
        return self.stats.copy()
    
    def cleanup(self) -> None:
        """Cleanup resources and connections."""
        self.foreign_key_cache.clear()
        logger.info("Data generator cleanup completed")
