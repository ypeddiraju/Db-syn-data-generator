"""
Force Generation Script - Generates data for ALL tables regardless of current row count.
This script bypasses the preserve_existing_data setting and forces generation.
"""

import sys
import time
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from adventureworks_datagen.database.connection import DatabaseConnection
from adventureworks_datagen.core.intelligent_sql_generator import IntelligentSQLGenerator
from adventureworks_datagen.utils.config import ConfigManager

console = Console()

def force_generate_all_tables(target_records_per_table: int = 100000, 
                             clear_existing: bool = False,
                             specific_tables: list = None):
    """
    Force generation for all tables, ignoring current row counts.
    
    Args:
        target_records_per_table: Target number of records per table
        clear_existing: Whether to clear existing data first (DANGEROUS!)
        specific_tables: List of specific tables to process (None = all tables)
    """
    
    console.print(f"\n🔥 [bold red]FORCE GENERATION MODE[/bold red]")
    console.print(f"🎯 Target: [bold]{target_records_per_table:,}[/bold] records per table")
    console.print(f"🗑️  Clear existing: [bold]{'YES' if clear_existing else 'NO'}[/bold]")
    console.print(f"📋 Tables: [bold]{specific_tables if specific_tables else 'ALL TABLES'}[/bold]")
    
    if clear_existing:
        console.print("\n⚠️  [bold red]WARNING: This will DELETE all existing data![/bold red]")
        if not console.input("Type 'DELETE ALL DATA' to confirm: ") == "DELETE ALL DATA":
            console.print("[yellow]Operation cancelled.[/yellow]")
            return
    
    if not console.input(f"\nType 'FORCE GENERATE' to proceed: ") == "FORCE GENERATE":
        console.print("[yellow]Operation cancelled.[/yellow]")
        return
    
    try:
        # Load configuration
        config = ConfigManager()
        db_config = config.get_database_config()
        
        console.print(f"\n🔗 Connecting to: [bold]{db_config.database}[/bold] on [bold]{db_config.server}[/bold]")
        
        with DatabaseConnection(
            server=db_config.server,
            database=db_config.database,
            username=db_config.username,
            password=db_config.password,
            use_windows_auth=db_config.use_windows_auth,
            port=db_config.port,
            connection_timeout=30,
            command_timeout=600
        ) as db:
            
            console.print("✅ [green]Connected to database[/green]")
            
            # Initialize intelligent generator
            console.print("\n🧠 Initializing intelligent SQL generator...")
            generator = IntelligentSQLGenerator(db)
            
            # Get schema summary
            schema_summary = generator.get_schema_summary()
            tables_to_process = specific_tables or generator.generation_order
            
            console.print(f"📊 Found {len(tables_to_process)} tables to process")
            
            # Show current status
            console.print("\n📋 Current Table Status:")
            status_table = Table()
            status_table.add_column("Table", style="cyan", width=35)
            status_table.add_column("Current Rows", style="white", width=12)
            status_table.add_column("Action", style="yellow", width=25)
            
            total_current_records = 0
            for table_name in tables_to_process[:10]:  # Show first 10
                current_rows = schema_summary['table_details'].get(table_name, {}).get('current_rows', 0)
                total_current_records += current_rows
                
                if clear_existing:
                    action = f"DELETE + ADD {target_records_per_table:,}"
                else:
                    action = f"ADD {target_records_per_table:,}"
                
                status_table.add_row(table_name, f"{current_rows:,}", action)
            
            if len(tables_to_process) > 10:
                status_table.add_row("... more tables", "...", "...")
            
            console.print(status_table)
            console.print(f"\n📊 Total current records: [bold]{total_current_records:,}[/bold]")
            
            # Start force generation
            start_time = time.time()
            console.print(f"\n⚡ [bold]Starting FORCE generation...[/bold]")
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                
                main_task = progress.add_task("Force generating data...", total=len(tables_to_process))
                
                for table_name in tables_to_process:
                    progress.update(main_task, description=f"Processing {table_name}")
                    
                    try:
                        # Clear existing data if requested
                        if clear_existing:
                            console.print(f"🗑️  Clearing {table_name}...")
                            clear_sql = f"DELETE FROM {table_name}"
                            db.cursor.execute(clear_sql)
                            db.connection.commit()
                        
                        # Force generate regardless of current count
                        console.print(f"⚡ Generating {target_records_per_table:,} records for {table_name}...")
                        generator._generate_table_data_sql_native(table_name, target_records_per_table)
                        
                        # Verify generation
                        new_count = db.get_table_row_count(table_name)
                        console.print(f"✅ {table_name}: {new_count:,} total records")
                        
                    except Exception as e:
                        console.print(f"❌ {table_name}: {str(e)}")
                        continue
                    
                    progress.advance(main_task)
            
            # Final summary
            total_time = time.time() - start_time
            final_summary = generator.get_schema_summary()
            total_final_records = sum(details.get('current_rows', 0) for details in final_summary['table_details'].values())
            
            console.print(f"\n🎉 [bold green]Force Generation Complete![/bold green]")
            console.print(f"⏱️  Total time: [bold]{total_time:.1f} seconds[/bold]")
            console.print(f"📊 Total records after generation: [bold]{total_final_records:,}[/bold]")
            console.print(f"📈 Records added: [bold]{total_final_records - total_current_records:,}[/bold]")
            
            if total_time > 0:
                speed = (total_final_records - total_current_records) / total_time
                console.print(f"🚀 Average generation speed: [bold]{speed:,.0f} records/second[/bold]")
            
    except Exception as e:
        console.print(f"\n❌ [bold red]Force generation failed:[/bold red] {e}")
        import traceback
        console.print(traceback.format_exc())

def main():
    """Main function with command line options."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Force generate data for all tables")
    parser.add_argument("--records", "-r", type=int, default=100000, 
                       help="Number of records per table (default: 100000)")
    parser.add_argument("--clear", action="store_true", 
                       help="Clear existing data first (DANGEROUS!)")
    parser.add_argument("--tables", "-t", 
                       help="Comma-separated list of specific tables")
    parser.add_argument("--dry-run", action="store_true",
                       help="Show what would be done without executing")
    
    args = parser.parse_args()
    
    specific_tables = None
    if args.tables:
        specific_tables = [t.strip() for t in args.tables.split(',')]
    
    if args.dry_run:
        console.print(f"\n🔍 [bold blue]DRY RUN MODE[/bold blue]")
        console.print(f"Would force generate {args.records:,} records per table")
        console.print(f"Clear existing: {'YES' if args.clear else 'NO'}")
        console.print(f"Tables: {specific_tables or 'ALL'}")
        console.print("\n[yellow]No actual changes would be made.[/yellow]")
        return
    
    force_generate_all_tables(
        target_records_per_table=args.records,
        clear_existing=args.clear,
        specific_tables=specific_tables
    )

if __name__ == "__main__":
    main()
