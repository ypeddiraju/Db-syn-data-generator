"""
Configuration management module.
Handles loading and validation of configuration from various sources.
"""

import os
import yaml
import json
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path
import structlog
from dotenv import load_dotenv

from ..utils.exceptions import ConfigurationError

logger = structlog.get_logger(__name__)


@dataclass
class DatabaseConfig:
    """Database connection configuration."""
    server: str = "localhost"
    database: str = "AdventureWorks2019"
    username: Optional[str] = None
    password: Optional[str] = None
    use_windows_auth: bool = True
    driver: str = "ODBC Driver 17 for SQL Server"
    port: Optional[int] = None
    connection_timeout: int = 30
    command_timeout: int = 300


@dataclass
class GenerationConfig:
    """Data generation configuration."""
    default_records_per_table: int = 100000
    batch_size: int = 1000
    null_probability: float = 0.05
    preserve_existing_data: bool = True
    max_workers: int = 4
    enable_progress_bar: bool = True
    enable_schema_validation: bool = True
    enable_dry_run: bool = False


@dataclass
class LoggingConfig:
    """Logging configuration."""
    level: str = "INFO"
    format: str = "json"
    file_path: Optional[str] = None
    enable_detailed_logging: bool = False


@dataclass
class AppConfig:
    """Main application configuration."""
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)


class ConfigManager:
    """Manages application configuration from multiple sources."""
    
    def __init__(self, config_file: Optional[str] = None, load_env: bool = True):
        """
        Initialize configuration manager.
        
        Args:
            config_file: Path to configuration file (YAML or JSON)
            load_env: Whether to load environment variables
        """
        self.config_file = config_file
        self.config = AppConfig()
        
        if load_env:
            self._load_env_variables()
        
        if config_file:
            self._load_config_file(config_file)
        
        self._override_with_env_vars()
        self._validate_config()
        
        logger.info("Configuration loaded", 
                   config_file=config_file,
                   database_server=self.config.database.server,
                   database_name=self.config.database.database)
    
    def _load_env_variables(self) -> None:
        """Load environment variables from .env file."""
        env_paths = ['.env', '.env.local']
        
        for env_path in env_paths:
            if os.path.exists(env_path):
                load_dotenv(env_path)
                logger.debug("Loaded environment file", path=env_path)
                break
    
    def _load_config_file(self, config_file: str) -> None:
        """Load configuration from YAML or JSON file."""
        config_path = Path(config_file)
        
        if not config_path.exists():
            raise ConfigurationError(f"Configuration file not found: {config_file}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                if config_path.suffix.lower() in ['.yaml', '.yml']:
                    config_data = yaml.safe_load(f)
                elif config_path.suffix.lower() == '.json':
                    config_data = json.load(f)
                else:
                    raise ConfigurationError(f"Unsupported config file format: {config_path.suffix}")
            
            self._merge_config_data(config_data)
            logger.info("Configuration file loaded", path=config_file)
            
        except (yaml.YAMLError, json.JSONDecodeError) as e:
            raise ConfigurationError(f"Failed to parse configuration file: {str(e)}") from e
        except Exception as e:
            raise ConfigurationError(f"Failed to load configuration file: {str(e)}") from e
    
    def _merge_config_data(self, config_data: Dict[str, Any]) -> None:
        """Merge configuration data into the config object."""
        if 'database' in config_data:
            db_config = config_data['database']
            for key, value in db_config.items():
                if hasattr(self.config.database, key):
                    setattr(self.config.database, key, value)
        
        if 'generation' in config_data:
            gen_config = config_data['generation']
            for key, value in gen_config.items():
                if hasattr(self.config.generation, key):
                    setattr(self.config.generation, key, value)
        
        if 'logging' in config_data:
            log_config = config_data['logging']
            for key, value in log_config.items():
                if hasattr(self.config.logging, key):
                    setattr(self.config.logging, key, value)
    
    def _override_with_env_vars(self) -> None:
        """Override configuration with environment variables."""
        # Database configuration
        if os.getenv('DB_SERVER'):
            self.config.database.server = os.getenv('DB_SERVER')
        if os.getenv('DB_DATABASE'):
            self.config.database.database = os.getenv('DB_DATABASE')
        if os.getenv('DB_USERNAME'):
            self.config.database.username = os.getenv('DB_USERNAME')
        if os.getenv('DB_PASSWORD'):
            self.config.database.password = os.getenv('DB_PASSWORD')
        if os.getenv('DB_USE_WINDOWS_AUTH'):
            self.config.database.use_windows_auth = os.getenv('DB_USE_WINDOWS_AUTH').lower() == 'true'
        if os.getenv('DB_DRIVER'):
            self.config.database.driver = os.getenv('DB_DRIVER')
        if os.getenv('CONNECTION_TIMEOUT'):
            self.config.database.connection_timeout = int(os.getenv('CONNECTION_TIMEOUT'))
        if os.getenv('COMMAND_TIMEOUT'):
            self.config.database.command_timeout = int(os.getenv('COMMAND_TIMEOUT'))
        
        # Generation configuration
        if os.getenv('DEFAULT_RECORDS_PER_TABLE'):
            self.config.generation.default_records_per_table = int(os.getenv('DEFAULT_RECORDS_PER_TABLE'))
        if os.getenv('BATCH_SIZE'):
            self.config.generation.batch_size = int(os.getenv('BATCH_SIZE'))
        if os.getenv('NULL_PROBABILITY'):
            self.config.generation.null_probability = float(os.getenv('NULL_PROBABILITY'))
        if os.getenv('PRESERVE_EXISTING_DATA'):
            self.config.generation.preserve_existing_data = os.getenv('PRESERVE_EXISTING_DATA').lower() == 'true'
        if os.getenv('MAX_WORKERS'):
            self.config.generation.max_workers = int(os.getenv('MAX_WORKERS'))
        if os.getenv('ENABLE_PROGRESS_BAR'):
            self.config.generation.enable_progress_bar = os.getenv('ENABLE_PROGRESS_BAR').lower() == 'true'
        if os.getenv('ENABLE_SCHEMA_VALIDATION'):
            self.config.generation.enable_schema_validation = os.getenv('ENABLE_SCHEMA_VALIDATION').lower() == 'true'
        if os.getenv('ENABLE_DRY_RUN'):
            self.config.generation.enable_dry_run = os.getenv('ENABLE_DRY_RUN').lower() == 'true'
        
        # Logging configuration
        if os.getenv('LOG_LEVEL'):
            self.config.logging.level = os.getenv('LOG_LEVEL')
        if os.getenv('LOG_FORMAT'):
            self.config.logging.format = os.getenv('LOG_FORMAT')
        if os.getenv('LOG_FILE'):
            self.config.logging.file_path = os.getenv('LOG_FILE')
        if os.getenv('ENABLE_DETAILED_LOGGING'):
            self.config.logging.enable_detailed_logging = os.getenv('ENABLE_DETAILED_LOGGING').lower() == 'true'
    
    def _validate_config(self) -> None:
        """Validate configuration values."""
        # Database validation
        if not self.config.database.server:
            raise ConfigurationError("Database server is required")
        
        if not self.config.database.database:
            raise ConfigurationError("Database name is required")
        
        if not self.config.database.use_windows_auth:
            if not self.config.database.username or not self.config.database.password:
                raise ConfigurationError("Username and password required when not using Windows authentication")
        
        # Generation validation
        if self.config.generation.batch_size <= 0:
            raise ConfigurationError("Batch size must be positive")
        
        if not (0 <= self.config.generation.null_probability <= 1):
            raise ConfigurationError("Null probability must be between 0 and 1")
        
        if self.config.generation.max_workers <= 0:
            raise ConfigurationError("Max workers must be positive")
        
        # Logging validation
        valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if self.config.logging.level.upper() not in valid_log_levels:
            raise ConfigurationError(f"Invalid log level: {self.config.logging.level}")
        
        valid_log_formats = ['json', 'text', 'structured']
        if self.config.logging.format.lower() not in valid_log_formats:
            raise ConfigurationError(f"Invalid log format: {self.config.logging.format}")
    
    def get_database_config(self) -> DatabaseConfig:
        """Get database configuration."""
        return self.config.database
    
    def get_generation_config(self) -> GenerationConfig:
        """Get generation configuration."""
        return self.config.generation
    
    def get_logging_config(self) -> LoggingConfig:
        """Get logging configuration."""
        return self.config.logging
    
    def get_config(self) -> AppConfig:
        """Get complete application configuration."""
        return self.config
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            'database': {
                'server': self.config.database.server,
                'database': self.config.database.database,
                'username': self.config.database.username,
                'password': '***' if self.config.database.password else None,
                'use_windows_auth': self.config.database.use_windows_auth,
                'driver': self.config.database.driver,
                'connection_timeout': self.config.database.connection_timeout,
                'command_timeout': self.config.database.command_timeout,
            },
            'generation': {
                'default_records_per_table': self.config.generation.default_records_per_table,
                'batch_size': self.config.generation.batch_size,
                'null_probability': self.config.generation.null_probability,
                'preserve_existing_data': self.config.generation.preserve_existing_data,
                'max_workers': self.config.generation.max_workers,
                'enable_progress_bar': self.config.generation.enable_progress_bar,
                'enable_schema_validation': self.config.generation.enable_schema_validation,
                'enable_dry_run': self.config.generation.enable_dry_run,
            },
            'logging': {
                'level': self.config.logging.level,
                'format': self.config.logging.format,
                'file_path': self.config.logging.file_path,
                'enable_detailed_logging': self.config.logging.enable_detailed_logging,
            },
        }
    
    def save_config(self, file_path: str, format: str = 'yaml') -> None:
        """
        Save current configuration to file.
        
        Args:
            file_path: Path where to save the configuration
            format: File format ('yaml' or 'json')
        """
        config_dict = self.to_dict()
        
        # Remove sensitive information
        if config_dict['database']['password']:
            config_dict['database']['password'] = None
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                if format.lower() == 'yaml':
                    yaml.dump(config_dict, f, default_flow_style=False, indent=2)
                elif format.lower() == 'json':
                    json.dump(config_dict, f, indent=2)
                else:
                    raise ConfigurationError(f"Unsupported format: {format}")
            
            logger.info("Configuration saved", path=file_path, format=format)
            
        except Exception as e:
            raise ConfigurationError(f"Failed to save configuration: {str(e)}") from e
    
    @classmethod
    def create_default_config(cls, file_path: str = 'config/default.yaml') -> 'ConfigManager':
        """
        Create a default configuration file.
        
        Args:
            file_path: Path where to save the default configuration
            
        Returns:
            ConfigManager instance with default configuration
        """
        # Ensure config directory exists
        config_dir = Path(file_path).parent
        config_dir.mkdir(parents=True, exist_ok=True)
        
        # Create default configuration
        config_manager = cls()
        config_manager.save_config(file_path, 'yaml')
        
        logger.info("Default configuration created", path=file_path)
        return config_manager
