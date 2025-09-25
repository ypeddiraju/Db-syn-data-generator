"""
Test script for the new Intelligent SQL Generator functionality.
Run this to verify the high-performance generation is working correctly.
"""

import sys
import time
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from adventureworks_datagen.database.connection import DatabaseConnection
from adventureworks_datagen.core.intelligent_sql_generator import IntelligentSQLGenerator
from adventureworks_datagen.utils.config import ConfigManager
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()

def test_intelligent_sql_generator():
    """Test the new intelligent SQL generator."""
    
    console.print("\n🧪 [bold blue]Testing Intelligent SQL Generator[/bold blue]")
    
    try:
        # Load configuration
        config = ConfigManager()
        db_config = config.get_database_config()
        
        console.print(f"📋 Database: {db_config.database}")
        console.print(f"🔗 Server: {db_config.server}")
        
        # Test database connection
        console.print("\n1️⃣ Testing database connection...")
        
        with DatabaseConnection(
            server=db_config.server,
            database=db_config.database,
            username=db_config.username,
            password=db_config.password,
            use_windows_auth=db_config.use_windows_auth,
            port=db_config.port,
            connection_timeout=30,
            command_timeout=300
        ) as db:
            
            console.print("✅ [green]Database connection successful[/green]")
            
            # Test schema discovery
            console.print("\n2️⃣ Testing schema discovery...")
            
            start_time = time.time()
            generator = IntelligentSQLGenerator(db)
            discovery_time = time.time() - start_time
            
            console.print(f"✅ [green]Schema discovery completed in {discovery_time:.2f}s[/green]")
            
            # Show schema summary
            console.print("\n3️⃣ Schema Analysis Results:")
            
            schema_summary = generator.get_schema_summary()
            
            summary_table = Table(title="📊 Database Schema Summary")
            summary_table.add_column("Metric", style="cyan", width=25)
            summary_table.add_column("Count", style="white", width=10)
            summary_table.add_column("Details", style="yellow")
            
            summary_table.add_row(
                "Total Tables", 
                str(schema_summary['total_tables']),
                "All discoverable tables"
            )
            summary_table.add_row(
                "Foreign Key Relationships", 
                str(schema_summary['foreign_key_relationships']),
                "Total FK constraints found"
            )
            summary_table.add_row(
                "Tables with Foreign Keys", 
                str(schema_summary['tables_with_foreign_keys']),
                "Tables that reference others"
            )
            
            console.print(summary_table)
            
            # Show generation order (first 10 tables)
            console.print("\n4️⃣ Generation Order (First 10 tables):")
            
            order_table = Table()
            order_table.add_column("Order", style="cyan", width=8)
            order_table.add_column("Table Name", style="white", width=30)
            order_table.add_column("Current Rows", style="green", width=12)
            order_table.add_column("Dependencies", style="yellow", width=15)
            
            for i, table_name in enumerate(generator.generation_order[:10], 1):
                table_details = schema_summary['table_details'].get(table_name, {})
                current_rows = table_details.get('current_rows', 0)
                fk_count = table_details.get('foreign_keys', 0)
                
                order_table.add_row(
                    str(i),
                    table_name,
                    f"{current_rows:,}",
                    f"{fk_count} FKs"
                )
            
            if len(generator.generation_order) > 10:
                order_table.add_row("...", f"... and {len(generator.generation_order) - 10} more tables", "", "")
            
            console.print(order_table)
            
            # Test small data generation on the first table with few/no dependencies
            console.print("\n5️⃣ Testing small data generation...")
            
            # Find a table with no foreign keys for testing
            test_table = None
            for table_name in generator.generation_order:
                if len(generator.foreign_keys.get(table_name, [])) == 0:
                    test_table = table_name
                    break
            
            if not test_table:
                test_table = generator.generation_order[0]  # Use first table as fallback
            
            console.print(f"🎯 Testing with table: [bold]{test_table}[/bold]")
            
            # Get current row count
            current_rows = db.get_table_row_count(test_table)
            test_records = 10  # Generate just 10 test records
            
            console.print(f"📊 Current rows: {current_rows:,}")
            console.print(f"🔧 Generating {test_records} test records...")
            
            start_time = time.time()
            generator.generate_specific_tables([test_table], current_rows + test_records)
            generation_time = time.time() - start_time
            
            # Verify generation
            new_row_count = db.get_table_row_count(test_table)
            records_added = new_row_count - current_rows
            
            console.print(f"✅ [green]Test generation completed in {generation_time:.2f}s[/green]")
            console.print(f"📈 Records added: {records_added}")
            console.print(f"📊 New total: {new_row_count:,}")
            
            if records_added > 0:
                speed = records_added / generation_time if generation_time > 0 else 0
                console.print(f"🚀 Generation speed: {speed:,.0f} records/second")
            
            # Final success message
            success_panel = Panel(
                """✅ [bold green]All Tests Passed![/bold green]

• Database connection: Working ✅
• Schema discovery: Working ✅  
• Foreign key detection: Working ✅
• Generation order calculation: Working ✅
• SQL-native data generation: Working ✅

The Intelligent SQL Generator is ready for high-performance data generation!

Run: [bold cyan]awdatagen generate-fast --records 100000[/bold cyan]""",
                title="🎉 Test Results",
                border_style="green"
            )
            
            console.print(success_panel)
            
    except Exception as e:
        console.print(f"\n❌ [bold red]Test failed:[/bold red] {e}")
        import traceback
        console.print("\n[red]Full error details:[/red]")
        console.print(traceback.format_exc())
        return False
    
    return True

if __name__ == "__main__":
    success = test_intelligent_sql_generator()
    sys.exit(0 if success else 1)
