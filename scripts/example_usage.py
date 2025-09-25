"""
Example usage scripts for Adventure Works Data Generator.
"""

# Basic usage example
def basic_example():
    """Basic data generation example."""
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
        results = generator.generate_all_tables(target_records_per_table=100000)
        generator.print_generation_summary()

if __name__ == "__main__":
    basic_example()
