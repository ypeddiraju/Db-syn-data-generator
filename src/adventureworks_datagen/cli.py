"""
Command-line interface for Adventure Works Data Generator.
Provides easy-to-use commands for data generation and schema analysis.
"""

import click
import structlog
import sys
import os
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.progress import Progress
from rich.panel import Panel

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from adventureworks_datagen.database.connection import DatabaseConnection
from adventureworks_datagen.core.generator import DataGenerator
from adventureworks_datagen.core.schema_discovery import SchemaDiscovery
from adventureworks_datagen.core.intelligent_sql_generator import IntelligentSQLGenerator
from adventureworks_datagen.utils.config import ConfigManager
from adventureworks_datagen.utils.exceptions import (
    ConfigurationError, 
    DatabaseConnectionError,
    DataGenerationError
)

console = Console()
logger = structlog.get_logger(__name__)


def setup_logging(level: str = "INFO", format: str = "text", file_path: Optional[str] = None):
    """Setup structured logging configuration."""
    import logging
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer() if format == "json" else structlog.dev.ConsoleRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure standard logging
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        filename=file_path,
        format="%(message)s"
    )


@click.group()
@click.option('--config', '-c', type=click.Path(exists=True), 
              help='Configuration file path (YAML or JSON)')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.option('--quiet', '-q', is_flag=True, help='Suppress output')
@click.pass_context
def cli(ctx, config: Optional[str], verbose: bool, quiet: bool):
    """
    Adventure Works Data Generator - Generate synthetic data for Adventure Works database.
    
    This tool automatically discovers your database schema and generates realistic
    synthetic data while maintaining referential integrity.
    """
    # Ensure context object
    ctx.ensure_object(dict)
    
    try:
        # Load configuration
        config_manager = ConfigManager(config_file=config)
        ctx.obj['config'] = config_manager
        
        # Setup logging
        log_config = config_manager.get_logging_config()
        log_level = "DEBUG" if verbose else ("ERROR" if quiet else log_config.level)
        setup_logging(level=log_level, format=log_config.format, file_path=log_config.file_path)
        
        # Create logs directory if needed
        if log_config.file_path:
            log_dir = Path(log_config.file_path).parent
            log_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info("CLI initialized", config_file=config)
        
    except ConfigurationError as e:
        console.print(f"[red]Configuration Error: {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Initialization Error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option('--server', '-s', help='SQL Server instance name')
@click.option('--database', '-d', help='Database name')
@click.option('--username', '-u', help='SQL Server username')
@click.option('--password', '-p', help='SQL Server password', hide_input=True)
@click.option('--windows-auth/--sql-auth', default=None, 
              help='Use Windows authentication (default) or SQL Server authentication')
@click.pass_context
def test_connection(ctx, server: Optional[str], database: Optional[str], 
                   username: Optional[str], password: Optional[str], 
                   windows_auth: Optional[bool]):
    """Test database connection with current configuration."""
    config_manager = ctx.obj['config']
    db_config = config_manager.get_database_config()
    
    # Override config with command line arguments
    if server:
        db_config.server = server
    if database:
        db_config.database = database
    if username:
        db_config.username = username
    if password:
        db_config.password = password
    if windows_auth is not None:
        db_config.use_windows_auth = windows_auth
    
    console.print(Panel.fit(
        f"[bold]Testing Connection[/bold]\n"
        f"Server: {db_config.server}\n"
        f"Database: {db_config.database}\n"
        f"Authentication: {'Windows' if db_config.use_windows_auth else 'SQL Server'}",
        title="Database Connection Test"
    ))
    
    try:
        with console.status("[bold green]Connecting to database..."):
            with DatabaseConnection(
                server=db_config.server,
                database=db_config.database,
                username=db_config.username,
                password=db_config.password,
                use_windows_auth=db_config.use_windows_auth,
                connection_timeout=db_config.connection_timeout,
                command_timeout=db_config.command_timeout,
                driver=db_config.driver
            ) as db:
                # Test with a simple query
                result = db.execute_scalar("SELECT @@VERSION")
                
        console.print("[green]✓ Connection successful![/green]")
        console.print(f"[dim]SQL Server Version: {result[:100]}...[/dim]")
        
    except DatabaseConnectionError as e:
        console.print(f"[red]✗ Connection failed: {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]✗ Unexpected error: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option('--output', '-o', type=click.Path(), help='Save schema info to file')
@click.option('--format', 'output_format', type=click.Choice(['table', 'json', 'yaml']), 
              default='table', help='Output format')
@click.pass_context
def analyze_schema(ctx, output: Optional[str], output_format: str):
    """Analyze and display database schema information."""
    config_manager = ctx.obj['config']
    db_config = config_manager.get_database_config()
    
    console.print(Panel.fit(
        f"[bold]Analyzing Schema[/bold]\n"
        f"Database: {db_config.database}",
        title="Schema Analysis"
    ))
    
    try:
        with DatabaseConnection(
            server=db_config.server,
            database=db_config.database,
            username=db_config.username,
            password=db_config.password,
            use_windows_auth=db_config.use_windows_auth,
            connection_timeout=db_config.connection_timeout,
            command_timeout=db_config.command_timeout,
            driver=db_config.driver
        ) as db:
            
            with console.status("[bold blue]Discovering schema..."):
                schema_discovery = SchemaDiscovery(db)
                tables = schema_discovery.discover_all()
                generation_order = schema_discovery.get_generation_order()
            
            if output_format == 'table':
                _display_schema_table(tables, generation_order)
            elif output_format == 'json':
                _display_schema_json(tables, generation_order, output)
            elif output_format == 'yaml':
                _display_schema_yaml(tables, generation_order, output)
                
    except Exception as e:
        console.print(f"[red]Schema analysis failed: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.option('--records', '-r', type=int, help='Number of records per table')
@click.option('--tables', '-t', help='Comma-separated list of specific tables to generate')
@click.option('--batch-size', '-b', type=int, help='Batch size for insertions')
@click.option('--dry-run', is_flag=True, help='Show what would be generated without inserting')
@click.option('--preserve/--replace', default=None, 
              help='Preserve existing data or replace it')
@click.option('--progress/--no-progress', default=None, help='Show progress bars')
@click.pass_context
def generate(ctx, records: Optional[int], tables: Optional[str], 
            batch_size: Optional[int], dry_run: bool, 
            preserve: Optional[bool], progress: Optional[bool]):
    """Generate synthetic data for Adventure Works database."""
    config_manager = ctx.obj['config']
    db_config = config_manager.get_database_config()
    gen_config = config_manager.get_generation_config()
    
    # Override config with command line arguments
    target_records = records or gen_config.default_records_per_table
    batch_size = batch_size or gen_config.batch_size
    preserve_existing = preserve if preserve is not None else gen_config.preserve_existing_data
    show_progress = progress if progress is not None else gen_config.enable_progress_bar
    
    specific_tables = None
    if tables:
        specific_tables = [t.strip() for t in tables.split(',')]
    
    console.print(Panel.fit(
        f"[bold]Data Generation Configuration[/bold]\n"
        f"Database: {db_config.database}\n"
        f"Target Records: {target_records:,} per table\n"
        f"Batch Size: {batch_size:,}\n"
        f"Preserve Existing: {preserve_existing}\n"
        f"Dry Run: {dry_run}\n" +
        (f"Specific Tables: {', '.join(specific_tables)}\n" if specific_tables else ""),
        title="Generation Settings"
    ))
    
    if not dry_run:
        confirm = click.confirm(
            f"This will generate up to {target_records:,} records per table. Continue?",
            default=False
        )
        if not confirm:
            console.print("[yellow]Generation cancelled.[/yellow]")
            return
    
    try:
        with DatabaseConnection(
            server=db_config.server,
            database=db_config.database,
            username=db_config.username,
            password=db_config.password,
            use_windows_auth=db_config.use_windows_auth,
            connection_timeout=db_config.connection_timeout,
            command_timeout=db_config.command_timeout,
            driver=db_config.driver
        ) as db:
            
            generator = DataGenerator(
                db_connection=db,
                batch_size=batch_size,
                preserve_existing=preserve_existing,
                show_progress=show_progress
            )
            
            if dry_run:
                console.print("[yellow]DRY RUN - No data will be inserted[/yellow]")
                # Discover schema to show what would be generated
                generator.discover_schema()
                _display_generation_plan(generator, target_records, specific_tables)
            else:
                # Generate data
                if specific_tables:
                    _generate_specific_tables(generator, specific_tables, target_records)
                else:
                    results = generator.generate_all_tables(target_records)
                    _display_generation_results(results)
                
                generator.print_generation_summary()
                
    except Exception as e:
        console.print(f"[red]Data generation failed: {e}[/red]")
        logger.exception("Data generation failed")
        sys.exit(1)


@cli.command()
@click.option('--format', 'config_format', type=click.Choice(['yaml', 'json']), 
              default='yaml', help='Configuration file format')
@click.argument('output_path', type=click.Path())
def create_config(config_format: str, output_path: str):
    """Create a default configuration file."""
    try:
        config_manager = ConfigManager.create_default_config(output_path)
        console.print(f"[green]✓ Default configuration created: {output_path}[/green]")
        
        # Display the configuration
        console.print("\n[bold]Configuration Preview:[/bold]")
        config_dict = config_manager.to_dict()
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Section", style="cyan")
        table.add_column("Setting", style="white")
        table.add_column("Value", style="green")
        
        for section, settings in config_dict.items():
            for key, value in settings.items():
                table.add_row(section, key, str(value))
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Failed to create configuration: {e}[/red]")
        sys.exit(1)


def _display_schema_table(tables, generation_order):
    """Display schema information in table format."""
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Generation Order", style="cyan", width=5)
    table.add_column("Table", style="white", width=30)
    table.add_column("Columns", style="green", width=8)
    table.add_column("Primary Keys", style="yellow", width=8)
    table.add_column("Foreign Keys", style="red", width=8)
    table.add_column("Current Rows", style="blue", width=12)
    
    for i, table_name in enumerate(generation_order, 1):
        table_info = tables[table_name]
        table.add_row(
            str(i),
            table_name,
            str(len(table_info.columns)),
            str(len(table_info.primary_keys)),
            str(len(table_info.foreign_keys)),
            f"{table_info.current_row_count:,}"
        )
    
    console.print(table)
    console.print(f"\n[bold]Summary:[/bold] {len(tables)} tables discovered")


def _display_schema_json(tables, generation_order, output_file):
    """Display/save schema information in JSON format."""
    import json
    
    schema_data = {
        'generation_order': generation_order,
        'tables': {}
    }
    
    for table_name, table_info in tables.items():
        schema_data['tables'][table_name] = {
            'schema': table_info.schema_name,
            'table': table_info.table_name,
            'columns': len(table_info.columns),
            'primary_keys': table_info.primary_keys,
            'foreign_keys': [
                {'column': fk.column_name, 'references': f"{fk.referenced_table}.{fk.referenced_column}"}
                for fk in table_info.foreign_keys
            ],
            'current_row_count': table_info.current_row_count
        }
    
    json_output = json.dumps(schema_data, indent=2)
    
    if output_file:
        with open(output_file, 'w') as f:
            f.write(json_output)
        console.print(f"[green]Schema information saved to {output_file}[/green]")
    else:
        console.print(json_output)


def _display_schema_yaml(tables, generation_order, output_file):
    """Display/save schema information in YAML format."""
    import yaml
    
    schema_data = {
        'generation_order': generation_order,
        'tables': {}
    }
    
    for table_name, table_info in tables.items():
        schema_data['tables'][table_name] = {
            'schema': table_info.schema_name,
            'table': table_info.table_name,
            'columns': len(table_info.columns),
            'primary_keys': table_info.primary_keys,
            'foreign_keys': [
                {'column': fk.column_name, 'references': f"{fk.referenced_table}.{fk.referenced_column}"}
                for fk in table_info.foreign_keys
            ],
            'current_row_count': table_info.current_row_count
        }
    
    yaml_output = yaml.dump(schema_data, default_flow_style=False, indent=2)
    
    if output_file:
        with open(output_file, 'w') as f:
            f.write(yaml_output)
        console.print(f"[green]Schema information saved to {output_file}[/green]")
    else:
        console.print(yaml_output)


def _display_generation_plan(generator, target_records, specific_tables):
    """Display what would be generated in dry run mode."""
    console.print("[bold]Generation Plan (Dry Run):[/bold]\n")
    
    tables_to_process = specific_tables or generator.generation_order
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Table", style="white", width=30)
    table.add_column("Current Rows", style="blue", width=12)
    table.add_column("Target Rows", style="green", width=12)
    table.add_column("To Generate", style="yellow", width=12)
    
    total_to_generate = 0
    
    for table_name in tables_to_process:
        if table_name in generator.tables:
            table_info = generator.tables[table_name]
            current = table_info.current_row_count
            to_generate = max(0, target_records - current)
            total_to_generate += to_generate
            
            table.add_row(
                table_name,
                f"{current:,}",
                f"{target_records:,}",
                f"{to_generate:,}"
            )
    
    console.print(table)
    console.print(f"\n[bold]Total records to generate: {total_to_generate:,}[/bold]")


def _generate_specific_tables(generator, table_names, target_records):
    """Generate data for specific tables."""
    console.print(f"[bold]Generating data for {len(table_names)} specific tables...[/bold]\n")
    
    # Discover schema first
    generator.discover_schema()
    
    results = {}
    for table_name in table_names:
        if table_name not in generator.tables:
            console.print(f"[red]Warning: Table '{table_name}' not found in database[/red]")
            continue
        
        console.print(f"[bold blue]Processing {table_name}...[/bold blue]")
        try:
            result = generator.generate_table_data(table_name, target_records)
            results[table_name] = result
            console.print(f"[green]✓ {table_name}: {result['records_generated']:,} records generated[/green]")
        except Exception as e:
            console.print(f"[red]✗ {table_name}: {str(e)}[/red]")
            results[table_name] = {'error': str(e)}
    
    _display_generation_results(results)


def _display_generation_results(results):
    """Display generation results in a formatted table."""
    console.print("\n[bold]Generation Results:[/bold]")
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Table", style="white", width=30)
    table.add_column("Records Generated", style="green", width=15)
    table.add_column("Time Taken", style="blue", width=12)
    table.add_column("Status", style="yellow", width=12)
    
    total_generated = 0
    successful_tables = 0
    
    for table_name, result in results.items():
        if 'error' in result:
            table.add_row(table_name, "0", "-", "[red]Error[/red]")
        else:
            records = result.get('records_generated', 0)
            time_taken = result.get('time_taken', 0)
            status = result.get('status', 'unknown')
            
            total_generated += records
            if status == 'completed':
                successful_tables += 1
            
            table.add_row(
                table_name,
                f"{records:,}",
                f"{time_taken:.1f}s",
                status.title()
            )
    
    console.print(table)
    console.print(f"\n[bold green]Summary: {total_generated:,} total records generated across {successful_tables} tables[/bold green]")


@cli.command()
@click.option('--records', '-r', default=100000, help='Number of records per table')
@click.option('--method', '-m', 
              type=click.Choice(['sql-native', 'original']),
              default='sql-native',
              help='Generation method (sql-native is fastest)')
@click.option('--tables', '-t', help='Comma-separated list of specific tables to generate')
@click.option('--dry-run', is_flag=True, help='Show what would be generated without inserting')
@click.option('--force', is_flag=True, help='Force generation for all tables, ignoring existing data')
def generate_fast(records, method, tables, dry_run, force):
    """Generate data using high-performance SQL-native methods with full schema understanding."""
    
    console.print("\n🚀 [bold blue]High-Performance Data Generation[/bold blue]")
    
    # Performance information
    perf_panel = Panel(
        """[green]⭐⭐⭐⭐⭐ SQL Native Method[/green]
• Uses SQL Server native functions (NEWID, CHECKSUM, CHOOSE)
• Understands foreign key relationships and generates valid references
• Respects schema constraints and data types
• Generates data in proper dependency order
• Ultra-fast: ~500K records/second
• Maintains referential integrity""",
        title="🔥 Intelligent SQL Generation",
        border_style="green"
    )
    console.print(perf_panel)
    
    console.print(f"\n📊 Configuration:")
    console.print(f"• Method: [bold]{method}[/bold]")
    console.print(f"• Target records: [bold]{records:,}[/bold] per table")
    console.print(f"• Specific tables: [bold]{tables or 'All tables'}[/bold]")
    console.print(f"• Force generation: [bold]{'Yes' if force else 'No'}[/bold]")
    console.print(f"• Dry run: [bold]{dry_run}[/bold]")
    
    if not dry_run:
        if not click.confirm(f"\nThis will generate up to {records:,} records per table using {method} method. Continue?"):
            console.print("[yellow]Operation cancelled.[/yellow]")
            return
    
    try:
        # Load configuration
        config = ConfigManager()
        db_config = config.get_database_config()
        
        console.print(f"\n🔗 Connecting to database: [bold]{db_config.database}[/bold]")
        
        # Create database connection
        with DatabaseConnection(
            server=db_config.server,
            database=db_config.database,
            username=db_config.username,
            password=db_config.password,
            use_windows_auth=db_config.use_windows_auth,
            port=db_config.port,
            connection_timeout=30,
            command_timeout=600  # Longer timeout for large operations
        ) as db:
            
            console.print("✅ [green]Database connection established[/green]")
            
            if method == 'sql-native':
                # Use the new intelligent SQL generator
                console.print("\n🧠 [bold]Initializing Intelligent SQL Generator...[/bold]")
                generator = IntelligentSQLGenerator(db)
                
                # Show schema summary
                schema_summary = generator.get_schema_summary()
                
                schema_table = Table(title="📋 Database Schema Summary")
                schema_table.add_column("Metric", style="cyan")
                schema_table.add_column("Value", style="white")
                
                schema_table.add_row("Total Tables", str(schema_summary['total_tables']))
                schema_table.add_row("Tables with Foreign Keys", str(schema_summary['tables_with_foreign_keys']))
                schema_table.add_row("Foreign Key Relationships", str(schema_summary['foreign_key_relationships']))
                
                console.print(schema_table)
                
                if dry_run:
                    console.print("\n[yellow]DRY RUN - No data will be inserted[/yellow]")
                    console.print("\n📋 Generation Order:")
                    for i, table_name in enumerate(generator.generation_order, 1):
                        current_rows = schema_summary['table_details'].get(table_name, {}).get('current_rows', 0)
                        records_needed = max(0, records - current_rows)
                        
                        if records_needed > 0:
                            console.print(f"  {i:2d}. {table_name} → {records_needed:,} new records")
                        else:
                            console.print(f"  {i:2d}. {table_name} → [green]sufficient data ({current_rows:,} rows)[/green]")
                    
                    console.print(f"\n[bold green]Dry run complete![/bold green]")
                    return
                
                # Start generation
                import time
                start_time = time.time()
                
                console.print(f"\n⚡ [bold]Starting high-performance generation...[/bold]")
                
                if tables:
                    # Generate specific tables
                    table_list = [t.strip() for t in tables.split(',')]
                    if force:
                        # Force generation for specific tables
                        for table_name in table_list:
                            generator._generate_table_data_sql_native(table_name, records)
                    else:
                        generator.generate_specific_tables(table_list, records)
                else:
                    # Generate all tables
                    generator.generate_all_tables(records, force_generate=force)
                
                total_time = time.time() - start_time
                
                # Show final summary
                final_summary = generator.get_schema_summary()
                total_records = sum(details.get('current_rows', 0) for details in final_summary['table_details'].values())
                
                console.print(f"\n🎉 [bold green]High-Performance Generation Complete![/bold green]")
                console.print(f"⏱️  Total time: [bold]{total_time:.1f} seconds[/bold]")
                console.print(f"📊 Total records in database: [bold]{total_records:,}[/bold]")
                console.print(f"🚀 Average speed: [bold]{total_records/total_time:,.0f} records/second[/bold]")
                
            else:
                # Fall back to original method
                console.print("\n🔄 [bold]Using original generation method...[/bold]")
                
                generator = DataGenerator(
                    db_connection=db,
                    batch_size=1000,
                    preserve_existing=True
                )
                
                if tables:
                    table_list = [t.strip() for t in tables.split(',')]
                    for table_name in table_list:
                        console.print(f"Processing {table_name}...")
                        result = generator.generate_table_data(table_name, records)
                        console.print(f"✅ {table_name}: {result['records_generated']:,} records")
                else:
                    results = generator.generate_all_tables(target_records_per_table=records)
                    _display_generation_results(results)
                
    except DatabaseConnectionError as e:
        console.print(f"\n[red]❌ Database connection failed:[/red] {e}")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[red]❌ Generation failed:[/red] {e}")
        logger.exception("Generation failed")
        sys.exit(1)


def main():
    """Main CLI entry point."""
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        sys.exit(130)
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {e}[/red]")
        logger.exception("Unexpected error in CLI")
        sys.exit(1)


if __name__ == '__main__':
    main()
