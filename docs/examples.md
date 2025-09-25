# Usage Examples

This document provides comprehensive examples of using the Adventure Works Data Generator.

## Quick Start Examples

### 1. Generate 100K Records for All Tables

```bash
# Using CLI
awdatagen generate --records 100000

# Or with specific batch size
awdatagen generate --records 100000 --batch-size 2000
```

```python
# Using Python API
from adventureworks_datagen import DataGenerator, DatabaseConnection

with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    generator = DataGenerator(db_connection=db, batch_size=1000)
    results = generator.generate_all_tables(target_records_per_table=100000)
    generator.print_generation_summary()
```

### 2. Generate Data for Specific Tables

```bash
# CLI - specific tables
awdatagen generate --tables "Person.Person,Production.Product,Sales.Customer" --records 50000
```

```python
# Python API - specific table
from adventureworks_datagen import DataGenerator, DatabaseConnection

with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    generator = DataGenerator(db_connection=db)
    
    # Discover schema first
    generator.discover_schema()
    
    # Generate for specific table
    result = generator.generate_table_data("Person.Person", 50000)
    print(f"Generated {result['records_generated']} records")
```

### 3. Dry Run - Preview What Will Be Generated

```bash
# CLI dry run
awdatagen generate --records 100000 --dry-run
```

```python
# Python API - schema analysis
from adventureworks_datagen.core.schema_discovery import SchemaDiscovery
from adventureworks_datagen.database.connection import DatabaseConnection

with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    schema = SchemaDiscovery(db)
    tables = schema.discover_all()
    
    # Show what would be generated
    for table_name in schema.get_generation_order():
        table_info = tables[table_name]
        current = table_info.current_row_count
        target = 100000
        to_generate = max(0, target - current)
        print(f"{table_name}: {current:,} current, {to_generate:,} to generate")
```

## Configuration Examples

### 1. Using Environment Variables

Create `.env` file:
```bash
DB_SERVER=sql-server.company.com
DB_DATABASE=AdventureWorks2019
DB_USE_WINDOWS_AUTH=false
DB_USERNAME=dataloader
DB_PASSWORD=secure_password

DEFAULT_RECORDS_PER_TABLE=250000
BATCH_SIZE=2000
NULL_PROBABILITY=0.1
PRESERVE_EXISTING_DATA=false
```

```python
from adventureworks_datagen.utils.config import ConfigManager

# Automatically loads .env file
config = ConfigManager()
db_config = config.get_database_config()
print(f"Server: {db_config.server}")
print(f"Database: {db_config.database}")
```

### 2. Using YAML Configuration

Create `config/custom.yaml`:
```yaml
database:
  server: sql-server.company.com
  database: AdventureWorks2019
  use_windows_auth: false
  username: dataloader
  password: secure_password
  connection_timeout: 60
  command_timeout: 600

generation:
  default_records_per_table: 250000
  batch_size: 2000
  null_probability: 0.1
  preserve_existing_data: false
  enable_progress_bar: true

logging:
  level: DEBUG
  format: json
  file_path: logs/custom.log
```

```bash
# Use custom config with CLI
awdatagen --config config/custom.yaml generate --records 100000
```

```python
# Use custom config with Python API
from adventureworks_datagen.utils.config import ConfigManager
from adventureworks_datagen import DataGenerator, DatabaseConnection

config = ConfigManager(config_file="config/custom.yaml")
db_config = config.get_database_config()
gen_config = config.get_generation_config()

with DatabaseConnection(
    server=db_config.server,
    database=db_config.database,
    username=db_config.username,
    password=db_config.password,
    use_windows_auth=db_config.use_windows_auth
) as db:
    generator = DataGenerator(
        db_connection=db,
        batch_size=gen_config.batch_size,
        preserve_existing=gen_config.preserve_existing_data
    )
    results = generator.generate_all_tables(gen_config.default_records_per_table)
```

### 3. Creating Default Configuration

```bash
# Create default YAML config
awdatagen create-config config/default.yaml

# Create JSON config
awdatagen create-config --format json config/default.json
```

## Advanced Usage Examples

### 1. Custom Data Generation with Hooks

```python
from adventureworks_datagen.core.data_factory import DataFactory
from adventureworks_datagen.core.schema_discovery import ColumnInfo

class CustomDataFactory(DataFactory):
    """Custom data factory with business-specific logic."""
    
    def generate_value(self, column, table_name):
        # Custom logic for specific tables/columns
        if table_name.lower() == "sales.customer" and column.name.lower() == "accountnumber":
            # Generate custom account numbers
            return f"AW{self.fake.random_int(10000, 99999)}"
        
        elif table_name.lower() == "production.product" and column.name.lower() == "productnumber":
            # Generate custom product numbers
            categories = ["BK", "CA", "CL", "FR", "GL", "HL", "ML", "PA", "PD", "SA", "TO"]
            return f"{self.fake.random_element(categories)}-{self.fake.random_int(1000, 9999)}"
        
        # Use default generation for other columns
        return super().generate_value(column, table_name)

# Use custom factory
from adventureworks_datagen.core.generator import DataGenerator

with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    generator = DataGenerator(db_connection=db)
    
    # Replace default factory with custom one
    generator.data_factory = CustomDataFactory()
    
    # Generate data
    results = generator.generate_all_tables(100000)
```

### 2. Parallel Data Generation

```python
import threading
from concurrent.futures import ThreadPoolExecutor
from adventureworks_datagen import DataGenerator, DatabaseConnection

def generate_table_data(table_name, target_records):
    """Generate data for a single table in a separate thread."""
    with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
        generator = DataGenerator(db_connection=db, show_progress=False)
        generator.discover_schema()
        result = generator.generate_table_data(table_name, target_records)
        print(f"✓ {table_name}: {result['records_generated']} records generated")
        return result

# Get table list first
with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    schema = SchemaDiscovery(db)
    tables = schema.discover_all()
    
    # Get independent tables (no foreign keys)
    independent_tables = [
        name for name, info in tables.items() 
        if not info.foreign_keys
    ]

# Generate data in parallel for independent tables
with ThreadPoolExecutor(max_workers=4) as executor:
    futures = []
    for table_name in independent_tables:
        future = executor.submit(generate_table_data, table_name, 50000)
        futures.append((table_name, future))
    
    # Wait for completion
    for table_name, future in futures:
        try:
            result = future.result(timeout=3600)  # 1 hour timeout
        except Exception as e:
            print(f"✗ {table_name}: {e}")
```

### 3. Data Generation with Validation

```python
from adventureworks_datagen import DataGenerator, DatabaseConnection
from adventureworks_datagen.core.schema_discovery import SchemaDiscovery

class ValidatingDataGenerator(DataGenerator):
    """Data generator with built-in validation."""
    
    def generate_table_data(self, table_name, target_records):
        # Pre-generation validation
        if not self.validate_table_before_generation(table_name):
            raise ValueError(f"Table {table_name} failed validation")
        
        # Generate data
        result = super().generate_table_data(table_name, target_records)
        
        # Post-generation validation
        if not self.validate_table_after_generation(table_name, result):
            raise ValueError(f"Generated data for {table_name} failed validation")
        
        return result
    
    def validate_table_before_generation(self, table_name):
        """Validate table before generation."""
        table_info = self.tables.get(table_name)
        if not table_info:
            return False
        
        # Check for required foreign key data
        for fk in table_info.foreign_keys:
            ref_count = self.db.get_table_row_count(fk.referenced_table)
            if ref_count == 0:
                print(f"Warning: Referenced table {fk.referenced_table} has no data")
                return False
        
        return True
    
    def validate_table_after_generation(self, table_name, result):
        """Validate table after generation."""
        if result.get('status') != 'completed':
            return False
        
        # Check record count
        expected = result.get('records_generated', 0)
        if expected == 0:
            return True
        
        # Verify data was actually inserted
        actual = self.db.get_table_row_count(table_name)
        initial = result.get('current_count', 0)
        
        if actual < initial + expected * 0.95:  # Allow 5% tolerance
            print(f"Warning: Expected {expected} records, but only {actual - initial} were inserted")
            return False
        
        return True

# Use validating generator
with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    generator = ValidatingDataGenerator(db_connection=db)
    try:
        results = generator.generate_all_tables(50000)
        print("All validations passed!")
    except ValueError as e:
        print(f"Validation failed: {e}")
```

### 4. Progress Monitoring and Logging

```python
import logging
import structlog
from adventureworks_datagen import DataGenerator, DatabaseConnection
from adventureworks_datagen.utils.config import ConfigManager

# Setup detailed logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/detailed.log'),
        logging.StreamHandler()
    ]
)

# Configure structlog
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)

class MonitoredDataGenerator(DataGenerator):
    """Data generator with enhanced monitoring."""
    
    def generate_table_data(self, table_name, target_records):
        logger.info("Starting table generation", 
                   table=table_name, 
                   target_records=target_records)
        
        start_time = time.time()
        try:
            result = super().generate_table_data(table_name, target_records)
            
            generation_time = time.time() - start_time
            records_per_second = result.get('records_generated', 0) / max(generation_time, 0.001)
            
            logger.info("Table generation completed",
                       table=table_name,
                       records_generated=result.get('records_generated', 0),
                       time_taken=generation_time,
                       records_per_second=records_per_second,
                       status=result.get('status'))
            
            return result
            
        except Exception as e:
            generation_time = time.time() - start_time
            logger.error("Table generation failed",
                        table=table_name,
                        error=str(e),
                        time_taken=generation_time)
            raise

# Use monitored generator
with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    generator = MonitoredDataGenerator(db_connection=db)
    results = generator.generate_all_tables(100000)
```

### 5. Integration with Data Pipeline

```python
import json
from datetime import datetime
from pathlib import Path
from adventureworks_datagen import DataGenerator, DatabaseConnection

class PipelineDataGenerator:
    """Data generator integrated with data pipeline."""
    
    def __init__(self, config_file=None, output_dir="pipeline_output"):
        self.config = ConfigManager(config_file=config_file)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
    def generate_with_metadata(self, target_records_per_table=100000):
        """Generate data and create metadata files."""
        db_config = self.config.get_database_config()
        
        # Create run metadata
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        metadata = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "target_records_per_table": target_records_per_table,
            "database": {
                "server": db_config.server,
                "database": db_config.database
            },
            "tables": {},
            "summary": {}
        }
        
        with DatabaseConnection(
            server=db_config.server,
            database=db_config.database,
            use_windows_auth=db_config.use_windows_auth
        ) as db:
            generator = DataGenerator(db_connection=db)
            
            # Generate data
            results = generator.generate_all_tables(target_records_per_table)
            
            # Collect metadata
            stats = generator.get_statistics()
            metadata["summary"] = {
                "tables_processed": stats["tables_processed"],
                "total_records_generated": stats["total_records_generated"],
                "total_time": stats["total_time"],
                "errors": len(stats["errors"])
            }
            
            # Table-level metadata
            for table_name, result in results.items():
                metadata["tables"][table_name] = {
                    "records_generated": result.get("records_generated", 0),
                    "time_taken": result.get("time_taken", 0),
                    "status": result.get("status", "unknown"),
                    "error": result.get("error")
                }
        
        # Save metadata
        metadata_file = self.output_dir / f"generation_metadata_{run_id}.json"
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Create summary report
        self._create_summary_report(metadata, run_id)
        
        return metadata
    
    def _create_summary_report(self, metadata, run_id):
        """Create human-readable summary report."""
        report_file = self.output_dir / f"generation_report_{run_id}.txt"
        
        with open(report_file, 'w') as f:
            f.write("ADVENTURE WORKS DATA GENERATION REPORT\n")
            f.write("=" * 50 + "\n\n")
            
            f.write(f"Run ID: {metadata['run_id']}\n")
            f.write(f"Timestamp: {metadata['timestamp']}\n")
            f.write(f"Database: {metadata['database']['server']}.{metadata['database']['database']}\n")
            f.write(f"Target Records per Table: {metadata['target_records_per_table']:,}\n\n")
            
            summary = metadata['summary']
            f.write("SUMMARY\n")
            f.write("-" * 20 + "\n")
            f.write(f"Tables Processed: {summary['tables_processed']}\n")
            f.write(f"Total Records Generated: {summary['total_records_generated']:,}\n")
            f.write(f"Total Time: {summary['total_time']:.2f} seconds\n")
            f.write(f"Average Records/Second: {summary['total_records_generated'] / max(summary['total_time'], 1):.0f}\n")
            f.write(f"Errors: {summary['errors']}\n\n")
            
            f.write("TABLE DETAILS\n")
            f.write("-" * 20 + "\n")
            for table_name, table_data in metadata['tables'].items():
                f.write(f"{table_name}:\n")
                f.write(f"  Records Generated: {table_data['records_generated']:,}\n")
                f.write(f"  Time Taken: {table_data['time_taken']:.2f}s\n")
                f.write(f"  Status: {table_data['status']}\n")
                if table_data['error']:
                    f.write(f"  Error: {table_data['error']}\n")
                f.write("\n")

# Use pipeline generator
pipeline = PipelineDataGenerator(
    config_file="config/production.yaml",
    output_dir="data_generation_runs"
)

metadata = pipeline.generate_with_metadata(target_records_per_table=500000)
print(f"Generation completed. Run ID: {metadata['run_id']}")
```

## Testing Examples

### 1. Unit Testing Custom Components

```python
import unittest
from unittest.mock import Mock, patch
from adventureworks_datagen.core.data_factory import DataFactory
from adventureworks_datagen.core.schema_discovery import ColumnInfo

class TestCustomDataFactory(unittest.TestCase):
    
    def setUp(self):
        self.factory = DataFactory(null_probability=0.0)  # No nulls for testing
    
    def test_email_generation(self):
        """Test email column generation."""
        column = ColumnInfo(
            name="EmailAddress",
            data_type="varchar",
            max_length=50,
            is_nullable=True,
            default_value=None,
            numeric_precision=None,
            numeric_scale=None
        )
        
        value = self.factory.generate_value(column, "Person.Person")
        self.assertIsInstance(value, str)
        self.assertIn("@", value)
        self.assertLessEqual(len(value), 50)
    
    def test_integer_generation(self):
        """Test integer column generation."""
        column = ColumnInfo(
            name="Quantity",
            data_type="int",
            max_length=None,
            is_nullable=False,
            default_value=None,
            numeric_precision=None,
            numeric_scale=None
        )
        
        value = self.factory.generate_value(column, "Sales.OrderDetail")
        self.assertIsInstance(value, int)
        self.assertGreater(value, 0)
    
    def test_null_generation(self):
        """Test NULL value generation for nullable columns."""
        factory = DataFactory(null_probability=1.0)  # Always generate nulls
        
        column = ColumnInfo(
            name="MiddleName",
            data_type="varchar",
            max_length=50,
            is_nullable=True,
            default_value=None,
            numeric_precision=None,
            numeric_scale=None
        )
        
        value = factory.generate_value(column, "Person.Person")
        self.assertIsNone(value)

if __name__ == '__main__':
    unittest.main()
```

### 2. Integration Testing

```python
import unittest
from adventureworks_datagen import DataGenerator, DatabaseConnection
from adventureworks_datagen.utils.config import ConfigManager

class TestDataGenerationIntegration(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        """Setup test database connection."""
        cls.config = ConfigManager()
        cls.db_config = cls.config.get_database_config()
    
    def test_connection(self):
        """Test database connection."""
        with DatabaseConnection(
            server=self.db_config.server,
            database=self.db_config.database,
            use_windows_auth=self.db_config.use_windows_auth
        ) as db:
            self.assertTrue(db.is_connected())
            
            # Test simple query
            result = db.execute_scalar("SELECT 1")
            self.assertEqual(result, 1)
    
    def test_schema_discovery(self):
        """Test schema discovery functionality."""
        with DatabaseConnection(
            server=self.db_config.server,
            database=self.db_config.database,
            use_windows_auth=self.db_config.use_windows_auth
        ) as db:
            generator = DataGenerator(db_connection=db)
            tables = generator.discover_schema()
            
            # Verify Adventure Works tables exist
            self.assertIn("Person.Person", tables)
            self.assertIn("Production.Product", tables)
            self.assertIn("Sales.Customer", tables)
            
            # Verify table structure
            person_table = tables["Person.Person"]
            self.assertGreater(len(person_table.columns), 0)
            self.assertIn("BusinessEntityID", person_table.primary_keys)
    
    def test_small_data_generation(self):
        """Test generating small amount of data."""
        with DatabaseConnection(
            server=self.db_config.server,
            database=self.db_config.database,
            use_windows_auth=self.db_config.use_windows_auth
        ) as db:
            generator = DataGenerator(db_connection=db, show_progress=False)
            
            # Generate small amount of data for testing
            result = generator.generate_table_data("Person.ContactType", 10)
            
            self.assertEqual(result['status'], 'completed')
            self.assertGreaterEqual(result['records_generated'], 0)

if __name__ == '__main__':
    unittest.main()
```

These examples demonstrate various ways to use the Adventure Works Data Generator, from simple command-line usage to advanced programmatic integration with custom business logic and data pipelines.
