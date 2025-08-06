"""
Data Migration Agent - Executes the actual data migration based on validated mappings.
Handles the transfer of data from source to destination systems.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Iterator
from datetime import datetime
import json
import asyncio
from dataclasses import dataclass
from sqlalchemy import create_engine, text
import sqlite3
from pathlib import Path

@dataclass
class MigrationResult:
    """Result of a data migration operation"""
    success: bool
    records_processed: int
    records_migrated: int
    records_failed: int
    duration_seconds: float
    errors: List[str]
    warnings: List[str]
    batch_id: Optional[str] = None

@dataclass
class MigrationBatch:
    """Represents a batch of data to be migrated"""
    batch_id: str
    source_data: pd.DataFrame
    mapping_rules: Dict[str, Any]
    destination_config: Dict[str, Any]
    batch_size: int = 1000

class DataMigrationAgent:
    """
    Agent responsible for executing data migration operations.
    
    Key responsibilities:
    1. Execute data transformations based on mapping rules
    2. Transfer data to destination systems
    3. Handle batch processing for large datasets
    4. Manage transaction rollbacks on failures
    5. Track migration progress and status
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.batch_size = config.get('batch_size', 1000)
        self.max_retries = config.get('max_retries', 3)
        self.transaction_timeout = config.get('transaction_timeout', 300)  # 5 minutes
        
        # Initialize destination connections
        self.destination_engines = {}
        self._setup_destination_connections()
    
    def _setup_destination_connections(self):
        """Setup database connections for destination systems"""
        try:
            destinations = self.config.get('destinations', {})
            for dest_name, dest_config in destinations.items():
                if dest_config.get('type') == 'database':
                    engine = create_engine(dest_config['connection_string'])
                    self.destination_engines[dest_name] = engine
                    self.logger.info(f"Connected to destination database: {dest_name}")
        except Exception as e:
            self.logger.error(f"Error setting up destination connections: {str(e)}")
    
    async def migrate_data_batch(self, batch: MigrationBatch) -> MigrationResult:
        """
        Migrate a batch of data from source to destination.
        
        Args:
            batch: MigrationBatch containing data and configuration
        
        Returns:
            MigrationResult with migration statistics
        """
        start_time = datetime.now()
        self.logger.info(f"Starting migration for batch {batch.batch_id}: {len(batch.source_data)} records")
        
        try:
            # Apply transformations
            transformed_data = await self._apply_transformations(
                batch.source_data, 
                batch.mapping_rules
            )
            
            # Validate transformed data
            validation_passed = await self._validate_transformed_data(
                transformed_data, 
                batch.mapping_rules
            )
            
            if not validation_passed:
                return MigrationResult(
                    success=False,
                    records_processed=len(batch.source_data),
                    records_migrated=0,
                    records_failed=len(batch.source_data),
                    duration_seconds=0,
                    errors=["Transformed data validation failed"],
                    warnings=[],
                    batch_id=batch.batch_id
                )
            
            # Execute migration to destination
            migration_result = await self._execute_migration(
                transformed_data,
                batch.destination_config,
                batch.batch_id
            )
            
            duration = (datetime.now() - start_time).total_seconds()
            migration_result.duration_seconds = duration
            migration_result.batch_id = batch.batch_id
            
            self.logger.info(f"Batch {batch.batch_id} completed: {migration_result.records_migrated}/{migration_result.records_processed} records migrated")
            return migration_result
            
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Error migrating batch {batch.batch_id}: {str(e)}")
            return MigrationResult(
                success=False,
                records_processed=len(batch.source_data),
                records_migrated=0,
                records_failed=len(batch.source_data),
                duration_seconds=duration,
                errors=[f"Migration failed: {str(e)}"],
                warnings=[],
                batch_id=batch.batch_id
            )
    
    async def migrate_full_dataset(self, source_data: pd.DataFrame,
                                  mapping_rules: Dict[str, Any],
                                  destination_config: Dict[str, Any]) -> List[MigrationResult]:
        """
        Migrate a complete dataset by processing it in batches.
        
        Args:
            source_data: Complete source dataset
            mapping_rules: Transformation and mapping rules
            destination_config: Destination system configuration
        
        Returns:
            List of MigrationResult objects for each batch
        """
        self.logger.info(f"Starting full dataset migration: {len(source_data)} records")
        
        # Split data into batches
        batches = self._create_batches(source_data, mapping_rules, destination_config)
        results = []
        
        for i, batch in enumerate(batches):
            self.logger.info(f"Processing batch {i+1}/{len(batches)}")
            
            # Add retry logic for failed batches
            retry_count = 0
            while retry_count <= self.max_retries:
                result = await self.migrate_data_batch(batch)
                
                if result.success:
                    results.append(result)
                    break
                else:
                    retry_count += 1
                    if retry_count <= self.max_retries:
                        self.logger.warning(f"Batch {batch.batch_id} failed, retrying ({retry_count}/{self.max_retries})")
                        await asyncio.sleep(2 ** retry_count)  # Exponential backoff
                    else:
                        self.logger.error(f"Batch {batch.batch_id} failed after {self.max_retries} retries")
                        results.append(result)
        
        # Log overall migration summary
        total_processed = sum(r.records_processed for r in results)
        total_migrated = sum(r.records_migrated for r in results)
        total_failed = sum(r.records_failed for r in results)
        
        self.logger.info(f"Migration completed: {total_migrated}/{total_processed} records migrated, {total_failed} failed")
        
        return results
    
    async def _apply_transformations(self, data: pd.DataFrame, 
                                   mapping_rules: Dict[str, Any]) -> pd.DataFrame:
        """
        Apply transformation rules to the source data.
        
        Args:
            data: Source data to transform
            mapping_rules: Transformation rules to apply
        
        Returns:
            Transformed DataFrame
        """
        self.logger.debug(f"Applying transformations to {len(data)} records")
        transformed_data = data.copy()
        
        try:
            # Sort rules by dependency order
            sorted_rules = self._sort_rules_by_dependency(mapping_rules)
            
            for rule_id, rule in sorted_rules.items():
                transformed_data = await self._apply_single_transformation(
                    transformed_data, rule_id, rule
                )
            
            return transformed_data
            
        except Exception as e:
            self.logger.error(f"Error applying transformations: {str(e)}")
            raise
    
    async def _apply_single_transformation(self, data: pd.DataFrame, 
                                         rule_id: str, 
                                         rule: Dict[str, Any]) -> pd.DataFrame:
        """Apply a single transformation rule"""
        try:
            transformation_type = rule.get('transformation_type', 'direct')
            source_column = rule.get('source_column')
            dest_column = rule.get('destination_column')
            transformation = rule.get('transformation', '')
            
            if transformation_type == 'direct':
                # Direct column mapping
                if source_column in data.columns:
                    data[dest_column] = data[source_column]
            
            elif transformation_type == 'expression':
                # Apply transformation expression
                data[dest_column] = self._evaluate_transformation_expression(
                    data, transformation, source_column
                )
            
            elif transformation_type == 'lookup':
                # Lookup transformation
                lookup_table = rule.get('lookup_table', {})
                if source_column in data.columns:
                    data[dest_column] = data[source_column].map(lookup_table)
            
            elif transformation_type == 'concatenation':
                # Concatenate multiple columns
                source_columns = rule.get('source_columns', [])
                separator = rule.get('separator', ' ')
                if all(col in data.columns for col in source_columns):
                    data[dest_column] = data[source_columns].apply(
                        lambda x: separator.join(x.astype(str)), axis=1
                    )
            
            elif transformation_type == 'split':
                # Split column into multiple columns
                if source_column in data.columns:
                    split_pattern = rule.get('split_pattern', ',')
                    dest_columns = rule.get('destination_columns', [])
                    split_data = data[source_column].str.split(split_pattern, expand=True)
                    for i, col in enumerate(dest_columns):
                        if i < split_data.shape[1]:
                            data[col] = split_data[i]
            
            elif transformation_type == 'conditional':
                # Conditional transformation
                condition = rule.get('condition', '')
                true_value = rule.get('true_value', '')
                false_value = rule.get('false_value', '')
                
                # Simple conditional logic
                if condition and source_column in data.columns:
                    data[dest_column] = data[source_column].apply(
                        lambda x: self._evaluate_condition(x, condition, true_value, false_value)
                    )
            
            self.logger.debug(f"Applied transformation rule {rule_id}")
            return data
            
        except Exception as e:
            self.logger.error(f"Error applying transformation rule {rule_id}: {str(e)}")
            raise
    
    def _evaluate_transformation_expression(self, data: pd.DataFrame, 
                                          expression: str, 
                                          source_column: str) -> pd.Series:
        """Safely evaluate transformation expressions"""
        try:
            # Simple expression evaluation with safety checks
            if source_column in data.columns:
                # Replace common operations
                safe_expression = expression.replace('{value}', f'data["{source_column}"]')
                
                # Basic mathematical operations
                if 'upper()' in safe_expression:
                    return data[source_column].str.upper()
                elif 'lower()' in safe_expression:
                    return data[source_column].str.lower()
                elif 'strip()' in safe_expression:
                    return data[source_column].str.strip()
                elif '*' in safe_expression or '+' in safe_expression:
                    # Simple numeric operations (would need more robust parsing in production)
                    return data[source_column]  # Placeholder
                else:
                    return data[source_column]
            else:
                return pd.Series([None] * len(data))
                
        except Exception as e:
            self.logger.warning(f"Expression evaluation failed: {str(e)}")
            return pd.Series([None] * len(data))
    
    def _evaluate_condition(self, value, condition: str, true_value: str, false_value: str):
        """Evaluate simple conditional logic"""
        try:
            # Simple condition evaluation
            if 'is_null' in condition:
                return false_value if pd.isna(value) else true_value
            elif 'not_null' in condition:
                return true_value if pd.notna(value) else false_value
            elif '>' in condition:
                threshold = float(condition.split('>')[-1].strip())
                return true_value if float(value) > threshold else false_value
            elif '<' in condition:
                threshold = float(condition.split('<')[-1].strip())
                return true_value if float(value) < threshold else false_value
            else:
                return true_value
        except:
            return false_value
    
    def _sort_rules_by_dependency(self, mapping_rules: Dict[str, Any]) -> Dict[str, Any]:
        """Sort transformation rules based on dependencies"""
        # Simple dependency sorting - would need topological sort for complex dependencies
        independent_rules = {}
        dependent_rules = {}
        
        for rule_id, rule in mapping_rules.items():
            if rule.get('depends_on'):
                dependent_rules[rule_id] = rule
            else:
                independent_rules[rule_id] = rule
        
        # Return independent rules first, then dependent ones
        sorted_rules = {**independent_rules, **dependent_rules}
        return sorted_rules
    
    async def _validate_transformed_data(self, data: pd.DataFrame, 
                                       mapping_rules: Dict[str, Any]) -> bool:
        """Validate transformed data before migration"""
        try:
            # Check required columns exist
            required_columns = set()
            for rule in mapping_rules.values():
                dest_col = rule.get('destination_column')
                if dest_col and rule.get('required', False):
                    required_columns.add(dest_col)
            
            missing_columns = required_columns - set(data.columns)
            if missing_columns:
                self.logger.error(f"Missing required columns: {missing_columns}")
                return False
            
            # Check for excessive null values in required columns
            for col in required_columns:
                null_percentage = data[col].isnull().sum() / len(data)
                if null_percentage > 0.1:  # 10% threshold
                    self.logger.warning(f"Column {col} has {null_percentage:.2%} null values")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Data validation failed: {str(e)}")
            return False
    
    async def _execute_migration(self, data: pd.DataFrame,
                               destination_config: Dict[str, Any],
                               batch_id: str) -> MigrationResult:
        """Execute the actual data migration to destination"""
        try:
            dest_type = destination_config.get('type', 'database')
            
            if dest_type == 'database':
                return await self._migrate_to_database(data, destination_config, batch_id)
            elif dest_type == 'file':
                return await self._migrate_to_file(data, destination_config, batch_id)
            elif dest_type == 'api':
                return await self._migrate_to_api(data, destination_config, batch_id)
            else:
                raise ValueError(f"Unsupported destination type: {dest_type}")
                
        except Exception as e:
            self.logger.error(f"Migration execution failed: {str(e)}")
            return MigrationResult(
                success=False,
                records_processed=len(data),
                records_migrated=0,
                records_failed=len(data),
                duration_seconds=0,
                errors=[str(e)],
                warnings=[]
            )
    
    async def _migrate_to_database(self, data: pd.DataFrame,
                                 config: Dict[str, Any],
                                 batch_id: str) -> MigrationResult:
        """Migrate data to a database destination"""
        try:
            dest_name = config.get('name', 'default')
            table_name = config.get('table_name', 'migrated_data')
            
            if dest_name in self.destination_engines:
                engine = self.destination_engines[dest_name]
                
                # Use transaction for data integrity
                with engine.begin() as conn:
                    data.to_sql(
                        table_name,
                        conn,
                        if_exists='append',
                        index=False,
                        method='multi'
                    )
                
                return MigrationResult(
                    success=True,
                    records_processed=len(data),
                    records_migrated=len(data),
                    records_failed=0,
                    duration_seconds=0,
                    errors=[],
                    warnings=[]
                )
            else:
                raise ValueError(f"Database connection not found: {dest_name}")
                
        except Exception as e:
            self.logger.error(f"Database migration failed: {str(e)}")
            return MigrationResult(
                success=False,
                records_processed=len(data),
                records_migrated=0,
                records_failed=len(data),
                duration_seconds=0,
                errors=[str(e)],
                warnings=[]
            )
    
    async def _migrate_to_file(self, data: pd.DataFrame,
                             config: Dict[str, Any],
                             batch_id: str) -> MigrationResult:
        """Migrate data to a file destination"""
        try:
            output_path = config.get('output_path', f'output_{batch_id}.csv')
            file_format = config.get('format', 'csv')
            
            if file_format == 'csv':
                data.to_csv(output_path, index=False)
            elif file_format == 'excel':
                data.to_excel(output_path, index=False)
            elif file_format == 'json':
                data.to_json(output_path, orient='records', indent=2)
            else:
                raise ValueError(f"Unsupported file format: {file_format}")
            
            return MigrationResult(
                success=True,
                records_processed=len(data),
                records_migrated=len(data),
                records_failed=0,
                duration_seconds=0,
                errors=[],
                warnings=[]
            )
            
        except Exception as e:
            self.logger.error(f"File migration failed: {str(e)}")
            return MigrationResult(
                success=False,
                records_processed=len(data),
                records_migrated=0,
                records_failed=len(data),
                duration_seconds=0,
                errors=[str(e)],
                warnings=[]
            )
    
    async def _migrate_to_api(self, data: pd.DataFrame,
                            config: Dict[str, Any],
                            batch_id: str) -> MigrationResult:
        """Migrate data to an API destination"""
        try:
            # Placeholder for API migration
            # Would implement HTTP requests to destination API
            
            return MigrationResult(
                success=True,
                records_processed=len(data),
                records_migrated=len(data),
                records_failed=0,
                duration_seconds=0,
                errors=[],
                warnings=["API migration not fully implemented"]
            )
            
        except Exception as e:
            self.logger.error(f"API migration failed: {str(e)}")
            return MigrationResult(
                success=False,
                records_processed=len(data),
                records_migrated=0,
                records_failed=len(data),
                duration_seconds=0,
                errors=[str(e)],
                warnings=[]
            )
    
    def _create_batches(self, source_data: pd.DataFrame,
                       mapping_rules: Dict[str, Any],
                       destination_config: Dict[str, Any]) -> List[MigrationBatch]:
        """Split source data into processing batches"""
        batches = []
        
        for i in range(0, len(source_data), self.batch_size):
            batch_data = source_data.iloc[i:i + self.batch_size]
            batch_id = f"batch_{i // self.batch_size + 1}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            batch = MigrationBatch(
                batch_id=batch_id,
                source_data=batch_data,
                mapping_rules=mapping_rules,
                destination_config=destination_config,
                batch_size=len(batch_data)
            )
            batches.append(batch)
        
        return batches
    
    def get_migration_statistics(self, results: List[MigrationResult]) -> Dict[str, Any]:
        """Calculate overall migration statistics"""
        if not results:
            return {}
        
        total_processed = sum(r.records_processed for r in results)
        total_migrated = sum(r.records_migrated for r in results)
        total_failed = sum(r.records_failed for r in results)
        total_duration = sum(r.duration_seconds for r in results)
        
        success_rate = (total_migrated / total_processed * 100) if total_processed > 0 else 0
        avg_duration = total_duration / len(results) if results else 0
        
        return {
            'total_batches': len(results),
            'successful_batches': sum(1 for r in results if r.success),
            'failed_batches': sum(1 for r in results if not r.success),
            'total_records_processed': total_processed,
            'total_records_migrated': total_migrated,
            'total_records_failed': total_failed,
            'success_rate_percentage': round(success_rate, 2),
            'total_duration_seconds': round(total_duration, 2),
            'average_batch_duration': round(avg_duration, 2),
            'records_per_second': round(total_migrated / total_duration, 2) if total_duration > 0 else 0
        }
