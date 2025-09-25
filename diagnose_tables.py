"""
Diagnostic script to check table status and identify issues.
"""

import sys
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

def diagnose_table_issues():
    """Diagnose why some tables didn't get data generated."""
    
    console.print("\n🔍 [bold blue]Diagnosing Table Generation Issues[/bold blue]")
    
    try:
        config = ConfigManager()
        db_config = config.get_database_config()
        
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
            
            generator = IntelligentSQLGenerator(db)
            schema_summary = generator.get_schema_summary()
            
            target_records = 10000
            
            # Create comprehensive status table
            status_table = Table(title="📊 Complete Table Status Analysis")
            status_table.add_column("Table Name", style="cyan", width=35)
            status_table.add_column("Current Rows", style="white", width=12)
            status_table.add_column("Status", style="yellow", width=15)
            status_table.add_column("Issue Type", style="red", width=20)
            status_table.add_column("Action Needed", style="green", width=25)
            
            issues_found = {
                'sufficient_data': [],
                'identity_only': [],
                'no_insertable_columns': [],
                'needs_generation': [],
                'fk_dependencies': []
            }
            
            for table_name in generator.generation_order:
                table_details = schema_summary['table_details'].get(table_name, {})
                current_rows = table_details.get('current_rows', 0)
                
                # Check table structure for issues
                table_info = generator.schema_info.get(table_name, {})
                columns = table_info.get('columns', [])
                
                # Find insertable columns
                insertable_columns = [
                    col for col in columns
                    if not col.get('is_identity', False) and not col.get('is_computed', False)
                ]
                
                # Determine status and issue type
                if current_rows >= target_records:
                    status = "✅ Sufficient"
                    issue_type = "Already Complete"
                    action = "None needed"
                    issues_found['sufficient_data'].append(table_name)
                    
                elif len(insertable_columns) == 0:
                    status = "❌ Can't Insert"
                    issue_type = "Identity/Computed Only"
                    action = "Check table structure"
                    issues_found['identity_only'].append(table_name)
                    
                elif len(columns) == 0:
                    status = "❌ No Columns"
                    issue_type = "Schema Issue"
                    action = "Check table permissions"
                    issues_found['no_insertable_columns'].append(table_name)
                    
                else:
                    status = f"❌ Needs {target_records - current_rows:,}"
                    fk_count = len(generator.foreign_keys.get(table_name, []))
                    if fk_count > 0:
                        issue_type = f"Has {fk_count} FK Dependencies"
                        action = "Generate with dependencies"
                        issues_found['fk_dependencies'].append((table_name, fk_count))
                    else:
                        issue_type = "Ready for Generation"
                        action = "Generate data"
                        issues_found['needs_generation'].append(table_name)
                
                status_table.add_row(
                    table_name,
                    f"{current_rows:,}",
                    status,
                    issue_type,
                    action
                )
            
            console.print(status_table)
            
            # Summary of issues
            console.print(f"\n📋 [bold]Issue Summary:[/bold]")
            
            summary_table = Table()
            summary_table.add_column("Issue Type", style="cyan")
            summary_table.add_column("Count", style="white")
            summary_table.add_column("Tables", style="yellow")
            
            summary_table.add_row(
                "Already Have Sufficient Data",
                str(len(issues_found['sufficient_data'])),
                ", ".join(issues_found['sufficient_data'][:3]) + ("..." if len(issues_found['sufficient_data']) > 3 else "")
            )
            
            summary_table.add_row(
                "Identity/Computed Only",
                str(len(issues_found['identity_only'])),
                ", ".join(issues_found['identity_only'][:3]) + ("..." if len(issues_found['identity_only']) > 3 else "")
            )
            
            summary_table.add_row(
                "Need Generation (No FKs)",
                str(len(issues_found['needs_generation'])),
                ", ".join(issues_found['needs_generation'][:3]) + ("..." if len(issues_found['needs_generation']) > 3 else "")
            )
            
            summary_table.add_row(
                "Need Generation (With FKs)",
                str(len(issues_found['fk_dependencies'])),
                ", ".join([t[0] for t in issues_found['fk_dependencies'][:3]]) + ("..." if len(issues_found['fk_dependencies']) > 3 else "")
            )
            
            console.print(summary_table)
            
            # Provide specific solutions
            console.print(f"\n🔧 [bold]Recommended Actions:[/bold]")
            
            if issues_found['needs_generation']:
                console.print(f"1️⃣ [green]Generate data for tables without dependencies:[/green]")
                tables_str = ",".join(issues_found['needs_generation'][:5])
                console.print(f"   awdatagen generate-fast --tables \"{tables_str}\" --records {target_records}")
            
            if issues_found['fk_dependencies']:
                console.print(f"2️⃣ [green]Generate data for tables with FK dependencies:[/green]")
                fk_tables = [t[0] for t in issues_found['fk_dependencies'][:5]]
                tables_str = ",".join(fk_tables)
                console.print(f"   awdatagen generate-fast --tables \"{tables_str}\" --records {target_records}")
            
            if issues_found['identity_only']:
                console.print(f"3️⃣ [yellow]Check identity-only tables:[/yellow]")
                for table in issues_found['identity_only'][:3]:
                    console.print(f"   Check table structure: SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '{table.split('.')[-1]}'")
            
            # Check for generation errors
            console.print(f"\n4️⃣ [red]Check for generation errors in logs:[/red]")
            console.print(f"   Look for error messages in: logs/datagen.log")
            
            return issues_found
            
    except Exception as e:
        console.print(f"\n❌ [bold red]Diagnosis failed:[/bold red] {e}")
        import traceback
        console.print(traceback.format_exc())

if __name__ == "__main__":
    diagnose_table_issues()
