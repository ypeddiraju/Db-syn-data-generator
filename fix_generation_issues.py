"""
Script to fix common data generation issues.
"""

import sys
from pathlib import Path
import click
from typing import List

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from adventureworks_datagen.database.connection import DatabaseConnection
from adventureworks_datagen.core.intelligent_sql_generator import IntelligentSQLGenerator
from adventureworks_datagen.utils.config import ConfigManager
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

@click.command()
@click.option('--target-records', '-r', default=100000, help='Target records per table')
@click.option('--fix-fk-issues', is_flag=True, help='Fix foreign key dependency issues')
@click.option('--force-generation', is_flag=True, help='Force generation even for tables with sufficient data')
@click.option('--check-constraints', is_flag=True, help='Check and fix constraint issues')
@click.option('--dry-run', is_flag=True, help='Show what would be fixed without doing it')
def fix_generation_issues(target_records, fix_fk_issues, force_generation, check_constraints, dry_run):
    """Fix common data generation issues."""
    
    console.print("\n🔧 [bold blue]Fixing Data Generation Issues[/bold blue]")
    
    if dry_run:
        console.print("[yellow]DRY RUN MODE - No changes will be made[/yellow]\n")
    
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
            command_timeout=600
        ) as db:
            
            generator = IntelligentSQLGenerator(db)
            schema_summary = generator.get_schema_summary()
            
            console.print("📊 Analyzing tables for issues...")
            
            tables_to_fix = []
            constraint_issues = []
            fk_issues = []
            
            # Analyze each table
            for table_name in generator.generation_order:
                table_details = schema_summary['table_details'].get(table_name, {})
                current_rows = table_details.get('current_rows', 0)
                
                # Check if table needs generation
                needs_records = current_rows < target_records
                
                if force_generation or needs_records:
                    # Check for insertable columns
                    table_info = generator.schema_info.get(table_name, {})
                    columns = table_info.get('columns', [])
                    insertable_columns = [
                        col for col in columns
                        if not col.get('is_identity', False) and not col.get('is_computed', False)
                    ]
                    
                    if len(insertable_columns) > 0:
                        tables_to_fix.append((table_name, target_records - current_rows))
                        
                        # Check for FK issues
                        fk_count = len(generator.foreign_keys.get(table_name, []))
                        if fk_count > 0:
                            fk_issues.append((table_name, fk_count))
                    else:
                        constraint_issues.append(table_name)
            
            # Report findings
            console.print(f"\n📋 Found Issues:")
            console.print(f"• Tables needing data generation: {len(tables_to_fix)}")
            console.print(f"• Tables with FK dependencies: {len(fk_issues)}")
            console.print(f"• Tables with constraint issues: {len(constraint_issues)}")
            
            if dry_run:
                console.print(f"\n[yellow]DRY RUN - What would be done:[/yellow]")
                
                if tables_to_fix:
                    console.print(f"\n🔧 Would generate data for {len(tables_to_fix)} tables:")
                    for table_name, needed in tables_to_fix[:10]:
                        console.print(f"  • {table_name}: +{needed:,} records")
                    if len(tables_to_fix) > 10:
                        console.print(f"  • ... and {len(tables_to_fix) - 10} more tables")
                
                if constraint_issues and check_constraints:
                    console.print(f"\n⚠️  Would check constraint issues for:")
                    for table in constraint_issues:
                        console.print(f"  • {table}")
                
                return
            
            # Fix 1: Generate data for tables without FK issues first
            simple_tables = [t for t, _ in tables_to_fix if t not in [fk[0] for fk in fk_issues]]
            
            if simple_tables:
                console.print(f"\n1️⃣ Generating data for {len(simple_tables)} tables without FK dependencies...")
                
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console
                ) as progress:
                    
                    task = progress.add_task("Generating data...", total=len(simple_tables))
                    
                    for table_name in simple_tables:
                        progress.update(task, description=f"Processing {table_name}")
                        
                        try:
                            current_count = db.get_table_row_count(table_name)
                            records_needed = max(0, target_records - current_count)
                            
                            if records_needed > 0:
                                generator.generate_specific_tables([table_name], target_records)
                                console.print(f"✅ Generated {records_needed:,} records for {table_name}")
                            
                        except Exception as e:
                            console.print(f"❌ Failed to generate data for {table_name}: {str(e)}")
                            continue
                        
                        progress.advance(task)
            
            # Fix 2: Handle FK dependency issues
            if fix_fk_issues and fk_issues:
                console.print(f"\n2️⃣ Fixing FK dependency issues for {len(fk_issues)} tables...")
                
                # Sort by FK dependency count (fewer dependencies first)
                fk_issues.sort(key=lambda x: x[1])
                
                for table_name, fk_count in fk_issues:
                    console.print(f"🔗 Processing {table_name} (has {fk_count} FK dependencies)...")
                    
                    try:
                        # Ensure parent tables have data first
                        for fk in generator.foreign_keys.get(table_name, []):
                            parent_table = fk['references_table']
                            parent_count = db.get_table_row_count(parent_table)
                            
                            if parent_count == 0:
                                console.print(f"  ⚠️  Parent table {parent_table} has no data, generating minimal data...")
                                generator.generate_specific_tables([parent_table], min(1000, target_records))
                        
                        # Now generate data for the current table
                        current_count = db.get_table_row_count(table_name)
                        records_needed = max(0, target_records - current_count)
                        
                        if records_needed > 0:
                            generator.generate_specific_tables([table_name], target_records)
                            console.print(f"✅ Generated {records_needed:,} records for {table_name}")
                        
                    except Exception as e:
                        console.print(f"❌ Failed to fix FK issues for {table_name}: {str(e)}")
                        continue
            
            # Fix 3: Check constraint issues
            if check_constraints and constraint_issues:
                console.print(f"\n3️⃣ Checking constraint issues for {len(constraint_issues)} tables...")
                
                for table_name in constraint_issues:
                    console.print(f"🔍 Analyzing {table_name}...")
                    
                    try:
                        # Get detailed column information
                        query = f"""
                        SELECT 
                            COLUMN_NAME,
                            DATA_TYPE,
                            IS_NULLABLE,
                            COLUMNPROPERTY(OBJECT_ID(TABLE_SCHEMA + '.' + TABLE_NAME), COLUMN_NAME, 'IsIdentity') as IsIdentity,
                            COLUMNPROPERTY(OBJECT_ID(TABLE_SCHEMA + '.' + TABLE_NAME), COLUMN_NAME, 'IsComputed') as IsComputed
                        FROM INFORMATION_SCHEMA.COLUMNS
                        WHERE TABLE_SCHEMA + '.' + TABLE_NAME = '{table_name}'
                        ORDER BY ORDINAL_POSITION
                        """
                        
                        columns = db.execute_query(query)
                        
                        insertable = []
                        identity_cols = []
                        computed_cols = []
                        
                        for col in columns:
                            col_name, data_type, is_nullable, is_identity, is_computed = col
                            
                            if is_identity:
                                identity_cols.append(col_name)
                            elif is_computed:
                                computed_cols.append(col_name)
                            else:
                                insertable.append(col_name)
                        
                        console.print(f"  📊 {table_name} analysis:")
                        console.print(f"    • Total columns: {len(columns)}")
                        console.print(f"    • Insertable columns: {len(insertable)}")
                        console.print(f"    • Identity columns: {len(identity_cols)}")
                        console.print(f"    • Computed columns: {len(computed_cols)}")
                        
                        if len(insertable) == 0:
                            console.print(f"    ⚠️  No insertable columns - table structure may be view or system table")
                        
                    except Exception as e:
                        console.print(f"    ❌ Failed to analyze {table_name}: {str(e)}")
            
            console.print(f"\n🎉 [bold green]Issue fixing completed![/bold green]")
            console.print(f"Run 'python diagnose_tables.py' to verify fixes.")
            
    except Exception as e:
        console.print(f"\n❌ [bold red]Fix failed:[/bold red] {e}")
        import traceback
        console.print(traceback.format_exc())

if __name__ == "__main__":
    fix_generation_issues()
