import pandas as pd
import sqlalchemy as sa
from sqlalchemy import create_engine, text
from typing import Dict, List, Any, Optional
import json
import os
from datetime import datetime

from core.logging_config import logger
from core.database import db_manager
from core.config import config

class MigrationExecutorAgent:
    """Agent responsible for executing the actual data migration"""
    
    def __init__(self, database_url: str = None):
        self.database_url = database_url or config.DATABASE_URL
        self.engine = create_engine(self.database_url)
        self.batch_size = config.BATCH_SIZE
    
    async def execute_migration(self, 
                              excel_file_path: str,
                              approved_mappings: List[Dict[str, Any]],
                              dry_run: bool = False) -> Dict[str, Any]:
        """
        Execute the complete data migration
        
        Args:
            excel_file_path: Path to the source Excel file
            approved_mappings: List of approved mapping configurations
            dry_run: If True, validate but don't actually insert data
            
        Returns:
            Migration results with statistics and any errors
        """
        try:
            logger.info(f"Starting data migration from {excel_file_path}")
            logger.info(f"Processing {len(approved_mappings)} approved mappings")
            
            if dry_run:
                logger.info("Running in DRY RUN mode - no data will be inserted")
            
            # Load source data
            source_data = await self._load_source_data(excel_file_path)
            
            # Group mappings by destination table
            table_mappings = self._group_mappings_by_table(approved_mappings)
            
            migration_results = {
                "migration_id": f"migration_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                "source_file": excel_file_path,
                "total_mappings": len(approved_mappings),
                "tables_processed": 0,
                "total_records_processed": 0,
                "total_records_failed": 0,
                "table_results": {},
                "errors": [],
                "dry_run": dry_run,
                "started_at": datetime.utcnow().isoformat(),
                "completed_at": None
            }
            
            # Log migration start
            migration_log_id = db_manager.log_migration(
                source_file=excel_file_path,
                destination_table="multiple",
                mappings={"approved_mappings": approved_mappings},
                status="in_progress"
            )
            
            try:
                # Process each destination table
                for dest_table, mappings in table_mappings.items():
                    logger.info(f"Processing table: {dest_table}")
                    
                    table_result = await self._migrate_table(
                        dest_table, mappings, source_data, dry_run
                    )
                    
                    migration_results["table_results"][dest_table] = table_result
                    migration_results["tables_processed"] += 1
                    migration_results["total_records_processed"] += table_result["records_processed"]
                    migration_results["total_records_failed"] += table_result["records_failed"]
                    
                    if table_result["errors"]:
                        migration_results["errors"].extend(table_result["errors"])
                
                # Update final status
                final_status = "completed" if not migration_results["errors"] else "completed_with_errors"
                migration_results["completed_at"] = datetime.utcnow().isoformat()
                
                # Update migration log
                db_manager.update_migration_status(
                    migration_log_id,
                    status=final_status,
                    records_processed=migration_results["total_records_processed"],
                    records_failed=migration_results["total_records_failed"]
                )
                
                logger.info(f"Migration completed. Processed {migration_results['total_records_processed']} records")
                
                return migration_results
                
            except Exception as e:
                # Update migration log with error
                db_manager.update_migration_status(
                    migration_log_id,
                    status="failed",
                    error_message=str(e)
                )
                raise
                
        except Exception as e:
            logger.error(f"Error executing migration: {e}")
            raise
    
    async def _load_source_data(self, excel_file_path: str) -> Dict[str, pd.DataFrame]:
        """Load all data from Excel file"""
        try:
            logger.info(f"Loading source data from {excel_file_path}")
            
            if not os.path.exists(excel_file_path):
                raise FileNotFoundError(f"Excel file not found: {excel_file_path}")
            
            # Read all sheets
            excel_data = pd.read_excel(excel_file_path, sheet_name=None)
            
            # Clean data
            cleaned_data = {}
            for sheet_name, df in excel_data.items():
                # Remove empty rows and columns
                df = df.dropna(how='all').dropna(axis=1, how='all')
                
                # Clean column names
                df.columns = [str(col).strip() for col in df.columns]
                
                cleaned_data[sheet_name] = df
                logger.info(f"Loaded {len(df)} rows from sheet '{sheet_name}'")
            
            return cleaned_data
            
        except Exception as e:
            logger.error(f"Error loading source data: {e}")
            raise
    
    def _group_mappings_by_table(self, mappings: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Group mappings by destination table"""
        table_mappings = {}
        
        for mapping in mappings:
            dest_table = mapping.get('destination_table')
            if dest_table and dest_table.lower() != 'null':
                if dest_table not in table_mappings:
                    table_mappings[dest_table] = []
                table_mappings[dest_table].append(mapping)
        
        return table_mappings
    
    async def _migrate_table(self, 
                           dest_table: str,
                           mappings: List[Dict[str, Any]],
                           source_data: Dict[str, pd.DataFrame],
                           dry_run: bool) -> Dict[str, Any]:
        """Migrate data to a specific destination table"""
        try:
            table_result = {
                "table_name": dest_table,
                "records_processed": 0,
                "records_failed": 0,
                "errors": [],
                "mapping_details": []
            }
            
            # Prepare combined data for this table
            combined_data = await self._prepare_table_data(dest_table, mappings, source_data)
            
            if combined_data.empty:
                logger.warning(f"No data to migrate for table {dest_table}")
                return table_result
            
            logger.info(f"Prepared {len(combined_data)} rows for table {dest_table}")
            
            if dry_run:
                # Validate data without inserting
                validation_result = await self._validate_data(dest_table, combined_data)
                table_result.update(validation_result)
                table_result["records_processed"] = len(combined_data)
            else:
                # Actually insert data
                insert_result = await self._insert_data(dest_table, combined_data)
                table_result.update(insert_result)
            
            return table_result
            
        except Exception as e:
            logger.error(f"Error migrating table {dest_table}: {e}")
            table_result["errors"].append(str(e))
            return table_result
    
    async def _prepare_table_data(self, 
                                dest_table: str,
                                mappings: List[Dict[str, Any]],
                                source_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Prepare and combine data for a destination table"""
        combined_rows = []
        
        for mapping in mappings:
            try:
                # Get source table and columns
                source_columns = mapping.get('source_columns', [])
                if not source_columns:
                    continue
                
                # Find source table (infer from mapping or check all tables)
                source_table = None
                for table_name, df in source_data.items():
                    if all(col in df.columns for col in source_columns):
                        source_table = table_name
                        break
                
                if not source_table:
                    logger.warning(f"Could not find source table for columns: {source_columns}")
                    continue
                
                source_df = source_data[source_table]
                
                # Apply column mappings
                column_mappings = mapping.get('column_mappings', {})
                dest_columns = mapping.get('destination_columns', [])
                
                if not column_mappings and source_columns and dest_columns:
                    # Create default 1:1 mapping if not specified
                    column_mappings = dict(zip(source_columns, dest_columns))
                
                # Extract and transform data
                for _, row in source_df.iterrows():
                    mapped_row = {}
                    
                    for source_col, dest_col in column_mappings.items():
                        if source_col in row:
                            value = row[source_col]
                            
                            # Apply transforms if specified
                            if mapping.get('transform'):
                                value = await self._apply_transform(value, mapping['transform'])
                            
                            # Clean value
                            if pd.isna(value):
                                value = None
                            
                            mapped_row[dest_col] = value
                    
                    if mapped_row:  # Only add non-empty rows
                        combined_rows.append(mapped_row)
                        
            except Exception as e:
                logger.error(f"Error processing mapping {mapping}: {e}")
                continue
        
        if not combined_rows:
            return pd.DataFrame()
        
        # Create DataFrame and remove duplicates
        combined_df = pd.DataFrame(combined_rows)
        combined_df = combined_df.drop_duplicates()
        
        return combined_df
    
    async def _apply_transform(self, value: Any, transform: str) -> Any:
        """Apply transformation to a value"""
        try:
            if not transform or pd.isna(value):
                return value
            
            transform_lower = transform.lower()
            
            # Basic transformations
            if 'upper' in transform_lower:
                return str(value).upper()
            elif 'lower' in transform_lower:
                return str(value).lower()
            elif 'strip' in transform_lower:
                return str(value).strip()
            elif 'int' in transform_lower:
                return int(float(value))
            elif 'float' in transform_lower:
                return float(value)
            
            # Date transformations
            if 'date' in transform_lower:
                return pd.to_datetime(value)
            
            return value
            
        except Exception as e:
            logger.warning(f"Error applying transform '{transform}' to value '{value}': {e}")
            return value
    
    async def _validate_data(self, table_name: str, data: pd.DataFrame) -> Dict[str, Any]:
        """Validate data without inserting"""
        try:
            # Get table schema
            table_schema = db_manager.get_table_schema(table_name)
            
            validation_errors = []
            
            # Check if table exists
            if not table_schema:
                validation_errors.append(f"Destination table '{table_name}' does not exist")
            else:
                # Check column compatibility
                for column in data.columns:
                    if column not in table_schema:
                        validation_errors.append(f"Column '{column}' not found in table '{table_name}'")
            
            # Check for required columns (basic check)
            # This would need to be enhanced with actual table constraints
            
            return {
                "validation_passed": len(validation_errors) == 0,
                "validation_errors": validation_errors
            }
            
        except Exception as e:
            return {
                "validation_passed": False,
                "validation_errors": [f"Validation error: {str(e)}"]
            }
    
    async def _insert_data(self, table_name: str, data: pd.DataFrame) -> Dict[str, Any]:
        """Insert data into destination table"""
        try:
            total_rows = len(data)
            processed_rows = 0
            failed_rows = 0
            errors = []
            
            # Insert data in batches
            for start_idx in range(0, total_rows, self.batch_size):
                end_idx = min(start_idx + self.batch_size, total_rows)
                batch = data.iloc[start_idx:end_idx]
                
                try:
                    # Insert batch
                    batch.to_sql(
                        name=table_name,
                        con=self.engine,
                        if_exists='append',
                        index=False,
                        method='multi'
                    )
                    
                    processed_rows += len(batch)
                    logger.info(f"Inserted batch {start_idx//self.batch_size + 1}: {len(batch)} rows into {table_name}")
                    
                except Exception as e:
                    failed_rows += len(batch)
                    error_msg = f"Error inserting batch {start_idx//self.batch_size + 1}: {str(e)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
            
            return {
                "records_processed": processed_rows,
                "records_failed": failed_rows,
                "errors": errors
            }
            
        except Exception as e:
            logger.error(f"Error inserting data into {table_name}: {e}")
            return {
                "records_processed": 0,
                "records_failed": total_rows,
                "errors": [str(e)]
            }
    
    def export_migration_results(self, results: Dict[str, Any], output_path: str):
        """Export migration results to JSON file"""
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            with open(output_path, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            
            logger.info(f"Migration results exported to: {output_path}")
            
        except Exception as e:
            logger.error(f"Error exporting migration results: {e}")
            raise
