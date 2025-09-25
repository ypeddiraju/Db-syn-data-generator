"""
Adventure Works Data Generator Package
A comprehensive solution for generating synthetic data for Microsoft Adventure Works database.
"""

__version__ = "1.0.0"
__author__ = "Your Name"
__email__ = "your.email@example.com"

from .core.generator import DataGenerator
from .core.schema_discovery import SchemaDiscovery
from .core.data_factory import DataFactory
from .database.connection import DatabaseConnection

__all__ = [
    "DataGenerator",
    "SchemaDiscovery", 
    "DataFactory",
    "DatabaseConnection",
]
