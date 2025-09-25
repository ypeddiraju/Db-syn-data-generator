# Adventure Works Data Generator API Documentation

## Core Classes

### DataGenerator

The main orchestrator class that coordinates schema discovery, data generation, and database operations.

```python
from adventureworks_datagen.core.generator import DataGenerator
from adventureworks_datagen.database.connection import DatabaseConnection

# Initialize with database connection
with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    generator = DataGenerator(
        db_connection=db,
        batch_size=1000,
        preserve_existing=True,
        show_progress=True
    )
    
    # Generate data for all tables
    results = generator.generate_all_tables(target_records_per_table=100000)
```

#### Constructor Parameters

- `db_connection` (DatabaseConnection): Active database connection
- `batch_size` (int, default=1000): Number of records per batch insertion
- `null_probability` (float, default=0.05): Probability of generating NULL values
- `preserve_existing` (bool, default=True): Whether to preserve existing data
- `show_progress` (bool, default=True): Whether to show progress bars

#### Methods

##### `discover_schema() -> Dict[str, TableInfo]`
Discovers database schema and relationships.

Returns dictionary mapping table names to TableInfo objects.

##### `generate_all_tables(target_records_per_table: int) -> Dict[str, Dict]`
Generates data for all tables in dependency order.

- `target_records_per_table`: Target number of records per table
- Returns: Dictionary containing generation statistics per table

##### `generate_table_data(table_name: str, target_records: int) -> Dict`
Generates data for a specific table.

- `table_name`: Name of table to generate data for
- `target_records`: Target number of records to generate
- Returns: Dictionary containing generation statistics

### SchemaDiscovery

Discovers and analyzes database schema structure.

```python
from adventureworks_datagen.core.schema_discovery import SchemaDiscovery

schema_discovery = SchemaDiscovery(db_connection)
tables = schema_discovery.discover_all()
generation_order = schema_discovery.get_generation_order()
```

#### Methods

##### `discover_all() -> Dict[str, TableInfo]`
Discovers complete database schema including tables, columns, relationships.

##### `get_generation_order() -> List[str]`
Returns recommended order for data generation based on dependencies.

##### `get_table_info(table_name: str) -> Optional[TableInfo]`
Gets detailed information about a specific table.

##### `print_schema_summary()`
Prints comprehensive summary of discovered schema.

### DataFactory

Factory for generating realistic synthetic data.

```python
from adventureworks_datagen.core.data_factory import DataFactory

factory = DataFactory(locale='en_US', null_probability=0.05)
value = factory.generate_value(column_info, table_name)
```

#### Constructor Parameters

- `locale` (str, default='en_US'): Faker locale for generating localized data
- `null_probability` (float, default=0.05): Probability of generating NULL values

#### Methods

##### `generate_value(column: ColumnInfo, table_name: str) -> Any`
Generates appropriate value for a column based on its properties.

- `column`: Column information object
- `table_name`: Name of the table (for context-aware generation)
- Returns: Generated value appropriate for the column

##### `generate_batch(columns: List[ColumnInfo], table_name: str, batch_size: int) -> List[tuple]`
Generates a batch of rows for bulk insertion.

### DatabaseConnection

Manages SQL Server database connections with proper error handling.

```python
from adventureworks_datagen.database.connection import DatabaseConnection

# Context manager usage (recommended)
with DatabaseConnection(
    server="localhost",
    database="AdventureWorks2019",
    use_windows_auth=True
) as db:
    results = db.execute_query("SELECT * FROM Person.Person")

# Manual connection management
db = DatabaseConnection(server="localhost", database="AdventureWorks2019")
db.connect()
try:
    results = db.execute_query("SELECT COUNT(*) FROM Person.Person")
finally:
    db.disconnect()
```

#### Constructor Parameters

- `server` (str): SQL Server instance name
- `database` (str): Database name
- `username` (Optional[str]): SQL Server username
- `password` (Optional[str]): SQL Server password
- `use_windows_auth` (bool, default=True): Whether to use Windows authentication
- `connection_timeout` (int, default=30): Connection timeout in seconds
- `command_timeout` (int, default=300): Command timeout in seconds
- `driver` (str): ODBC driver name

#### Methods

##### `connect()`
Establishes database connection.

##### `disconnect()`
Closes database connection.

##### `is_connected() -> bool`
Checks if database connection is active.

##### `execute_query(query: str, params: Optional[Tuple] = None) -> List[Tuple]`
Executes a SELECT query and returns results.

##### `execute_batch(query: str, param_list: List[Tuple]) -> int`
Executes a batch of INSERT/UPDATE statements.

##### `execute_scalar(query: str, params: Optional[Tuple] = None) -> Any`
Executes query and returns single scalar value.

##### `get_table_row_count(table_name: str) -> int`
Gets current row count for a table.

##### `table_exists(table_name: str) -> bool`
Checks if a table exists in the database.

### ConfigManager

Manages application configuration from multiple sources.

```python
from adventureworks_datagen.utils.config import ConfigManager

# Load from default locations
config = ConfigManager()

# Load from specific file
config = ConfigManager(config_file="config/production.yaml")

# Get configuration sections
db_config = config.get_database_config()
gen_config = config.get_generation_config()
log_config = config.get_logging_config()
```

#### Constructor Parameters

- `config_file` (Optional[str]): Path to configuration file (YAML or JSON)
- `load_env` (bool, default=True): Whether to load environment variables

#### Methods

##### `get_database_config() -> DatabaseConfig`
Gets database configuration.

##### `get_generation_config() -> GenerationConfig`
Gets generation configuration.

##### `get_logging_config() -> LoggingConfig`
Gets logging configuration.

##### `save_config(file_path: str, format: str = 'yaml')`
Saves current configuration to file.

##### `create_default_config(file_path: str) -> ConfigManager`
Creates a default configuration file.

## Data Classes

### TableInfo

Information about a database table.

```python
@dataclass
class TableInfo:
    schema_name: str
    table_name: str
    full_name: str
    columns: List[ColumnInfo]
    primary_keys: List[str]
    foreign_keys: List[ForeignKeyInfo]
    identity_column: Optional[str]
    current_row_count: int
```

### ColumnInfo

Information about a database column.

```python
@dataclass
class ColumnInfo:
    name: str
    data_type: str
    max_length: Optional[int]
    is_nullable: bool
    default_value: Optional[str]
    numeric_precision: Optional[int]
    numeric_scale: Optional[int]
    is_identity: bool = False
    is_computed: bool = False
```

### ForeignKeyInfo

Information about a foreign key relationship.

```python
@dataclass
class ForeignKeyInfo:
    column_name: str
    referenced_table: str
    referenced_column: str
    constraint_name: str
    delete_rule: str
    update_rule: str
```

## Configuration Classes

### DatabaseConfig

Database connection configuration.

```python
@dataclass
class DatabaseConfig:
    server: str = "localhost"
    database: str = "AdventureWorks2019"
    username: Optional[str] = None
    password: Optional[str] = None
    use_windows_auth: bool = True
    driver: str = "ODBC Driver 17 for SQL Server"
    connection_timeout: int = 30
    command_timeout: int = 300
```

### GenerationConfig

Data generation configuration.

```python
@dataclass
class GenerationConfig:
    default_records_per_table: int = 100000
    batch_size: int = 1000
    null_probability: float = 0.05
    preserve_existing_data: bool = True
    max_workers: int = 4
    enable_progress_bar: bool = True
    enable_schema_validation: bool = True
    enable_dry_run: bool = False
```

### LoggingConfig

Logging configuration.

```python
@dataclass
class LoggingConfig:
    level: str = "INFO"
    format: str = "json"
    file_path: Optional[str] = None
    enable_detailed_logging: bool = False
```

## Exception Classes

### AdventureWorksDataGenError
Base exception for all data generator errors.

### DatabaseConnectionError
Raised when database connection fails.

### DatabaseQueryError
Raised when database query execution fails.

### SchemaDiscoveryError
Raised when schema discovery fails.

### DataGenerationError
Raised when data generation fails.

### ConfigurationError
Raised when configuration is invalid.

### ValidationError
Raised when data validation fails.

## Usage Examples

### Basic Usage

```python
from adventureworks_datagen import DataGenerator, DatabaseConnection
from adventureworks_datagen.utils.config import ConfigManager

# Load configuration
config = ConfigManager()
db_config = config.get_database_config()

# Generate data
with DatabaseConnection(
    server=db_config.server,
    database=db_config.database,
    use_windows_auth=db_config.use_windows_auth
) as db:
    generator = DataGenerator(db_connection=db)
    results = generator.generate_all_tables(target_records_per_table=50000)
    generator.print_generation_summary()
```

### Custom Configuration

```python
from adventureworks_datagen.utils.config import ConfigManager, DatabaseConfig, GenerationConfig

# Create custom configuration
db_config = DatabaseConfig(
    server="sql-server.company.com",
    database="AdventureWorks2019",
    username="dataloader",
    password="secure_password",
    use_windows_auth=False
)

gen_config = GenerationConfig(
    default_records_per_table=250000,
    batch_size=2000,
    null_probability=0.1,
    preserve_existing_data=False
)

# Use custom configuration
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

### Schema Analysis Only

```python
from adventureworks_datagen.core.schema_discovery import SchemaDiscovery
from adventureworks_datagen.database.connection import DatabaseConnection

with DatabaseConnection(server="localhost", database="AdventureWorks2019") as db:
    schema_discovery = SchemaDiscovery(db)
    tables = schema_discovery.discover_all()
    
    # Print schema summary
    schema_discovery.print_schema_summary()
    
    # Get specific table information
    person_table = schema_discovery.get_table_info("Person.Person")
    if person_table:
        print(f"Person.Person has {len(person_table.columns)} columns")
        print(f"Primary keys: {person_table.primary_keys}")
        print(f"Foreign keys: {len(person_table.foreign_keys)}")
```

### Custom Data Generation

```python
from adventureworks_datagen.core.data_factory import DataFactory
from adventureworks_datagen.core.schema_discovery import ColumnInfo

# Create custom data factory
factory = DataFactory(locale='en_US', null_probability=0.02)

# Generate data for specific column types
email_column = ColumnInfo(
    name="EmailAddress",
    data_type="varchar",
    max_length=50,
    is_nullable=True,
    default_value=None,
    numeric_precision=None,
    numeric_scale=None
)

email_value = factory.generate_value(email_column, "Person.Person")
print(f"Generated email: {email_value}")
```
