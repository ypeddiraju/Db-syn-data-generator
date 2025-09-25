"""Test configuration."""

import pytest
import sys
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Test configuration
pytest_plugins = []

# Test database configuration (use test database if available)
TEST_DATABASE_CONFIG = {
    "server": "localhost",
    "database": "AdventureWorksTest",  # Use test database if available
    "use_windows_auth": True,
    "connection_timeout": 10,
    "command_timeout": 30
}

# Fixtures
@pytest.fixture
def sample_column_info():
    """Sample column info for testing."""
    from adventureworks_datagen.core.schema_discovery import ColumnInfo
    return ColumnInfo(
        name="TestColumn",
        data_type="varchar",
        max_length=50,
        is_nullable=True,
        default_value=None,
        numeric_precision=None,
        numeric_scale=None
    )

@pytest.fixture
def mock_database_config():
    """Mock database configuration."""
    from adventureworks_datagen.utils.config import DatabaseConfig
    return DatabaseConfig(
        server="localhost",
        database="TestDB",
        use_windows_auth=True
    )
