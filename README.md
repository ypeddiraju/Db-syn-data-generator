# Adventure Works Data Generator

A comprehensive Python tool for generating realistic synthetic data for Microsoft Adventure Works databases. This tool automatically discovers your database schema, understands relationships, and generates millions of records while maintaining referential integrity.

## 🚀 Features

- **Automatic Schema Discovery**: Discovers tables, columns, relationships, and constraints automatically
- **Intelligent Data Generation**: Generates contextually appropriate data based on column names and types
- **Referential Integrity**: Maintains all foreign key relationships and constraints
- **Configurable**: Flexible configuration via YAML/JSON files and environment variables
- **Performance Optimized**: Bulk insertions with configurable batch sizes
- **Progress Tracking**: Real-time progress bars and detailed logging
- **CLI Interface**: Easy-to-use command-line interface with rich output
- **Modular Architecture**: Clean, extensible Python package structure

## 📋 Requirements

- Python 3.8+
- SQL Server with ODBC Driver 17+
- Microsoft Adventure Works database (any version)
- Windows Authentication or SQL Server Authentication

## 🛠️ Installation

### Quick Start

1. **Clone and setup**:
   ```bash
   git clone <repository-url>
   cd Db-syn-data-generator
   ```

2. **Run setup script**:
   ```bash
   # Windows
   setup.bat
   
   # Linux/Mac
   chmod +x setup.sh
   ./setup.sh
   ```

3. **Configure database connection**:
   ```bash
   # Copy and edit environment file
   cp .env.example .env
   # Edit .env with your database details
   ```

### Manual Installation

1. **Create virtual environment**:
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # Linux/Mac
   source venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Install in development mode**:
   ```bash
   pip install -e .
   ```

## ⚡ Quick Usage

### Command Line Interface

1. **Test database connection**:
   ```bash
   awdatagen test-connection
   ```

2. **Analyze database schema**:
   ```bash
   awdatagen analyze-schema
   ```

3. **Generate 100K records per table**:
   ```bash
   awdatagen generate --records 100000
   ```

4. **Generate data for specific tables**:
   ```bash
   awdatagen generate --tables "Person.Person,Production.Product" --records 50000
   ```

5. **Dry run to see what would be generated**:
   ```bash
   awdatagen generate --records 100000 --dry-run
   ```

### Python API

```python
from adventureworks_datagen import DataGenerator
from adventureworks_datagen.database import DatabaseConnection
from adventureworks_datagen.utils.config import ConfigManager

# Load configuration
config = ConfigManager()
db_config = config.get_database_config()

# Create database connection
with DatabaseConnection(
    server=db_config.server,
    database=db_config.database,
    use_windows_auth=db_config.use_windows_auth
) as db:
    
    # Initialize generator
    generator = DataGenerator(
        db_connection=db,
        batch_size=1000,
        preserve_existing=True
    )
    
    # Generate data for all tables
    results = generator.generate_all_tables(target_records_per_table=100000)
    
    # Print summary
    generator.print_generation_summary()
```

## 📁 Project Structure

```
Db-syn-data-generator/
├── src/
│   └── adventureworks_datagen/
│       ├── __init__.py
│       ├── cli.py                    # Command-line interface
│       ├── core/
│       │   ├── __init__.py
│       │   ├── generator.py          # Main data generator
│       │   ├── schema_discovery.py   # Schema analysis
│       │   └── data_factory.py       # Data generation logic
│       ├── database/
│       │   ├── __init__.py
│       │   └── connection.py         # Database connectivity
│       └── utils/
│           ├── __init__.py
│           ├── config.py             # Configuration management
│           └── exceptions.py         # Custom exceptions
├── config/
│   ├── default.yaml                  # Default configuration
│   └── production.json               # Production settings
├── tests/                            # Unit tests
├── docs/                             # Documentation
├── scripts/                          # Utility scripts
├── requirements.txt                  # Dependencies
├── requirements-prod.txt             # Production dependencies
├── setup.py                          # Package setup
├── setup.bat / setup.sh              # Setup scripts
├── .env.example                      # Environment template
└── README.md                         # This file
```

## ⚙️ Configuration

### Environment Variables (.env file)

```bash
# Database Configuration
DB_SERVER=localhost
DB_DATABASE=AdventureWorks2019
DB_USE_WINDOWS_AUTH=true
DB_USERNAME=
DB_PASSWORD=

# Generation Settings
DEFAULT_RECORDS_PER_TABLE=100000
BATCH_SIZE=1000
NULL_PROBABILITY=0.05
PRESERVE_EXISTING_DATA=true

# Performance Settings
MAX_WORKERS=4
CONNECTION_TIMEOUT=30
COMMAND_TIMEOUT=300

# Features
ENABLE_PROGRESS_BAR=true
ENABLE_SCHEMA_VALIDATION=true
ENABLE_DRY_RUN=false
```

### Configuration File (YAML)

```yaml
database:
  server: localhost
  database: AdventureWorks2019
  use_windows_auth: true
  connection_timeout: 30
  command_timeout: 300

generation:
  default_records_per_table: 100000
  batch_size: 1000
  null_probability: 0.05
  preserve_existing_data: true
  enable_progress_bar: true

logging:
  level: INFO
  format: json
  file_path: logs/datagen.log
```

## 📊 How It Works

### 1. Schema Discovery
- Queries `INFORMATION_SCHEMA` views to discover tables and columns
- Identifies primary keys, foreign keys, and constraints
- Builds dependency graph for correct generation order
- Detects identity columns and computed columns

### 2. Intelligent Data Generation
- **Pattern Recognition**: Recognizes column patterns (email, phone, address, etc.)
- **Context Awareness**: Generates appropriate data based on table context
- **Type Matching**: Respects SQL Server data types and constraints
- **Relationship Handling**: Maintains foreign key relationships

### 3. Data Insertion
- **Batch Processing**: Inserts data in configurable batches for performance
- **Dependency Order**: Processes tables in correct order based on relationships
- **Error Handling**: Continues processing even if individual batches fail
- **Progress Tracking**: Real-time progress indicators

## 🎯 Supported Data Types

- **Strings**: `varchar`, `nvarchar`, `char`, `nchar`, `text`
- **Numbers**: `int`, `bigint`, `smallint`, `tinyint`, `decimal`, `float`
- **Dates**: `datetime`, `datetime2`, `date`, `time`, `datetimeoffset`
- **Other**: `bit`, `uniqueidentifier`, `xml`, `binary`, `varbinary`

## 🧠 Smart Column Recognition

The tool recognizes common column patterns and generates appropriate data:

| Pattern | Generated Data |
|---------|----------------|
| `*email*` | Valid email addresses |
| `*phone*` | Phone numbers |
| `*address*` | Street addresses |
| `*city*` | City names |
| `*name*` | Person/company names |
| `*price*`, `*cost*` | Monetary values |
| `*date*` | Contextual dates |
| `*flag*`, `*status*` | Boolean/status values |

## 🔧 CLI Commands

### `test-connection`
Test database connectivity with current configuration.

```bash
awdatagen test-connection [OPTIONS]

Options:
  -s, --server TEXT       SQL Server instance name
  -d, --database TEXT     Database name
  -u, --username TEXT     SQL Server username
  -p, --password TEXT     SQL Server password
  --windows-auth/--sql-auth  Authentication method
```

### `analyze-schema`
Analyze and display database schema information.

```bash
awdatagen analyze-schema [OPTIONS]

Options:
  -o, --output PATH       Save schema info to file
  --format [table|json|yaml]  Output format (default: table)
```

### `generate`
Generate synthetic data for the database.

```bash
awdatagen generate [OPTIONS]

Options:
  -r, --records INTEGER   Number of records per table
  -t, --tables TEXT       Comma-separated list of specific tables
  -b, --batch-size INTEGER  Batch size for insertions
  --dry-run              Show what would be generated without inserting
  --preserve/--replace    Preserve existing data or replace it
  --progress/--no-progress  Show progress bars
```

### `create-config`
Create a default configuration file.

```bash
awdatagen create-config [OPTIONS] OUTPUT_PATH

Options:
  --format [yaml|json]    Configuration file format (default: yaml)
```

## 📈 Performance Tips

1. **Optimize Batch Size**: Start with 1000, increase for better performance
2. **Use SSD Storage**: Database on SSD significantly improves performance
3. **Increase Memory**: More RAM allows larger batches and better caching
4. **Parallel Processing**: Use multiple workers for large datasets
5. **Network Optimization**: Use local database connection when possible

## 🧪 Testing

Run the test suite:

```bash
# Install test dependencies
pip install -r requirements.txt

# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=adventureworks_datagen --cov-report=html
```

## 🐛 Troubleshooting

### Common Issues

1. **ODBC Driver Not Found**
   ```
   Solution: Install Microsoft ODBC Driver 17 for SQL Server
   Download from: https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server
   ```

2. **Permission Denied**
   ```
   Solution: Ensure your SQL Server user has INSERT permissions on all tables
   ```

3. **Foreign Key Violations**
   ```
   Solution: The tool handles this automatically, but ensure referenced tables have data
   ```

4. **Memory Issues with Large Datasets**
   ```
   Solution: Reduce batch_size in configuration or use --batch-size parameter
   ```

### Debug Mode

Enable detailed logging:

```bash
awdatagen --verbose generate --records 1000 --dry-run
```

Or set in configuration:
```yaml
logging:
  level: DEBUG
  enable_detailed_logging: true
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Clone repository
git clone <repository-url>
cd Db-syn-data-generator

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Install in development mode
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install

# Run tests
pytest
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Microsoft Adventure Works sample database
- Faker library for synthetic data generation
- Click library for CLI interface
- Rich library for beautiful terminal output

## 📞 Support

- **Documentation**: [Link to full documentation]
- **Issues**: [GitHub Issues](https://github.com/yourusername/adventureworks-datagen/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/adventureworks-datagen/discussions)

---

**⭐ If this project helped you, please consider giving it a star!**
