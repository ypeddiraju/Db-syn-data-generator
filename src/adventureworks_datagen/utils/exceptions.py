"""
Custom exceptions for the Adventure Works Data Generator.
"""


class AdventureWorksDataGenError(Exception):
    """Base exception for all data generator errors."""
    pass


class DatabaseConnectionError(AdventureWorksDataGenError):
    """Raised when database connection fails."""
    pass


class DatabaseQueryError(AdventureWorksDataGenError):
    """Raised when database query execution fails."""
    pass


class SchemaDiscoveryError(AdventureWorksDataGenError):
    """Raised when schema discovery fails."""
    pass


class DataGenerationError(AdventureWorksDataGenError):
    """Raised when data generation fails."""
    pass


class ConfigurationError(AdventureWorksDataGenError):
    """Raised when configuration is invalid."""
    pass


class ValidationError(AdventureWorksDataGenError):
    """Raised when data validation fails."""
    pass
