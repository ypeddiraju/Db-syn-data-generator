"""
Basic unit tests for Adventure Works Data Generator.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from adventureworks_datagen.core.data_factory import DataFactory
from adventureworks_datagen.core.schema_discovery import ColumnInfo
from adventureworks_datagen.database.connection import DatabaseConnection
from adventureworks_datagen.utils.config import ConfigManager, DatabaseConfig
from adventureworks_datagen.utils.exceptions import ConfigurationError


class TestDataFactory(unittest.TestCase):
    """Test data factory functionality."""
    
    def setUp(self):
        self.factory = DataFactory(null_probability=0.0)
    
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
    
    def test_string_length_constraint(self):
        """Test string length constraints."""
        column = ColumnInfo(
            name="ShortCode",
            data_type="varchar",
            max_length=5,
            is_nullable=False,
            default_value=None,
            numeric_precision=None,
            numeric_scale=None
        )
        
        value = self.factory.generate_value(column, "Test.Table")
        self.assertIsInstance(value, str)
        self.assertLessEqual(len(value), 5)


class TestDatabaseConnection(unittest.TestCase):
    """Test database connection functionality."""
    
    @patch('pyodbc.connect')
    def test_connection_string_windows_auth(self, mock_connect):
        """Test Windows authentication connection string."""
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_connection.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_connection
        
        db = DatabaseConnection(
            server="localhost",
            database="AdventureWorks2019",
            use_windows_auth=True
        )
        
        db.connect()
        
        # Verify connection string
        call_args = mock_connect.call_args[0][0]
        self.assertIn("Trusted_Connection=yes", call_args)
        self.assertIn("SERVER=localhost", call_args)
        self.assertIn("DATABASE=AdventureWorks2019", call_args)
    
    @patch('pyodbc.connect')
    def test_connection_string_sql_auth(self, mock_connect):
        """Test SQL Server authentication connection string."""
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_connection.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_connection
        
        db = DatabaseConnection(
            server="localhost",
            database="AdventureWorks2019",
            username="testuser",
            password="testpass",
            use_windows_auth=False
        )
        
        db.connect()
        
        # Verify connection string
        call_args = mock_connect.call_args[0][0]
        self.assertIn("UID=testuser", call_args)
        self.assertIn("PWD=testpass", call_args)
        self.assertNotIn("Trusted_Connection", call_args)


class TestConfigManager(unittest.TestCase):
    """Test configuration management."""
    
    def test_default_config(self):
        """Test default configuration creation."""
        with patch.dict('os.environ', {}, clear=True):
            config = ConfigManager(load_env=False)
            
            self.assertEqual(config.config.database.server, "localhost")
            self.assertEqual(config.config.database.database, "AdventureWorks2019")
            self.assertTrue(config.config.database.use_windows_auth)
    
    def test_env_override(self):
        """Test environment variable override."""
        with patch.dict('os.environ', {
            'DB_SERVER': 'remote-server',
            'DB_DATABASE': 'TestDB',
            'BATCH_SIZE': '2000',
            'NULL_PROBABILITY': '0.1'
        }):
            config = ConfigManager(load_env=False)
            
            self.assertEqual(config.config.database.server, "remote-server")
            self.assertEqual(config.config.database.database, "TestDB")
            self.assertEqual(config.config.generation.batch_size, 2000)
            self.assertEqual(config.config.generation.null_probability, 0.1)
    
    def test_validation_error(self):
        """Test configuration validation errors."""
        with patch.dict('os.environ', {'BATCH_SIZE': '-1'}):
            with self.assertRaises(ConfigurationError):
                ConfigManager(load_env=False)


class TestColumnInfo(unittest.TestCase):
    """Test column information data class."""
    
    def test_column_creation(self):
        """Test column info creation."""
        column = ColumnInfo(
            name="TestColumn",
            data_type="varchar",
            max_length=100,
            is_nullable=True,
            default_value=None,
            numeric_precision=None,
            numeric_scale=None
        )
        
        self.assertEqual(column.name, "TestColumn")
        self.assertEqual(column.data_type, "varchar")
        self.assertEqual(column.max_length, 100)
        self.assertTrue(column.is_nullable)
        self.assertFalse(column.is_identity)
        self.assertFalse(column.is_computed)


if __name__ == '__main__':
    unittest.main()
