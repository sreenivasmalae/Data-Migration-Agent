"""
Validation Agent - Validates mapping rules and data quality during migration.
Ensures data integrity and catches issues before they propagate.
"""

import logging
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import json
import asyncio
from dataclasses import dataclass

@dataclass
class ValidationResult:
    """Result of a validation check"""
    is_valid: bool
    message: str
    severity: str  # 'error', 'warning', 'info'
    affected_records: int = 0
    details: Optional[Dict[str, Any]] = None

class ValidationAgent:
    """
    Agent responsible for validating data and mappings throughout the migration process.
    
    Key responsibilities:
    1. Validate mapping rules for correctness
    2. Check data quality issues
    3. Verify data types and constraints
    4. Flag inconsistencies and anomalies
    5. Generate validation reports
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.validation_rules = {}
        self.quality_thresholds = {
            'null_percentage': 0.1,  # Max 10% nulls allowed
            'duplicate_percentage': 0.05,  # Max 5% duplicates allowed
            'outlier_threshold': 3  # Standard deviations for outlier detection
        }
    
    async def validate_mapping_rules(self, mapping_rules: Dict[str, Any]) -> List[ValidationResult]:
        """
        Validate mapping rules for correctness and completeness.
        
        Args:
            mapping_rules: Dictionary containing mapping rules to validate
        
        Returns:
            List of validation results
        """
        self.logger.info(f"Validating {len(mapping_rules)} mapping rules")
        results = []
        
        try:
            # Check for required fields
            required_fields = ['source_column', 'destination_column', 'transformation']
            for rule_id, rule in mapping_rules.items():
                missing_fields = [field for field in required_fields if field not in rule]
                if missing_fields:
                    results.append(ValidationResult(
                        is_valid=False,
                        message=f"Rule {rule_id} missing required fields: {missing_fields}",
                        severity='error',
                        details={'rule_id': rule_id, 'missing_fields': missing_fields}
                    ))
                
                # Validate transformation syntax
                if 'transformation' in rule:
                    validation = self._validate_transformation(rule['transformation'])
                    if not validation.is_valid:
                        results.append(validation)
                
                # Check for circular dependencies
                if self._has_circular_dependency(rule_id, rule, mapping_rules):
                    results.append(ValidationResult(
                        is_valid=False,
                        message=f"Circular dependency detected in rule {rule_id}",
                        severity='error',
                        details={'rule_id': rule_id}
                    ))
            
            # Check for orphaned mappings
            orphaned = self._find_orphaned_mappings(mapping_rules)
            if orphaned:
                results.append(ValidationResult(
                    is_valid=False,
                    message=f"Found {len(orphaned)} orphaned mappings",
                    severity='warning',
                    details={'orphaned_rules': orphaned}
                ))
            
            self.logger.info(f"Mapping validation completed: {len(results)} issues found")
            return results
            
        except Exception as e:
            self.logger.error(f"Error validating mapping rules: {str(e)}")
            return [ValidationResult(
                is_valid=False,
                message=f"Validation failed: {str(e)}",
                severity='error'
            )]
    
    async def validate_data_quality(self, data: pd.DataFrame, 
                                   validation_rules: Optional[Dict] = None) -> List[ValidationResult]:
        """
        Perform comprehensive data quality validation.
        
        Args:
            data: DataFrame to validate
            validation_rules: Optional custom validation rules
        
        Returns:
            List of validation results
        """
        self.logger.info(f"Validating data quality for {len(data)} records")
        results = []
        
        try:
            # Check for null values
            null_check = self._check_null_values(data)
            results.extend(null_check)
            
            # Check for duplicates
            duplicate_check = self._check_duplicates(data)
            results.extend(duplicate_check)
            
            # Check data types
            type_check = self._check_data_types(data)
            results.extend(type_check)
            
            # Check for outliers in numeric columns
            outlier_check = self._check_outliers(data)
            results.extend(outlier_check)
            
            # Check referential integrity if rules provided
            if validation_rules:
                integrity_check = self._check_referential_integrity(data, validation_rules)
                results.extend(integrity_check)
            
            # Check data completeness
            completeness_check = self._check_data_completeness(data)
            results.extend(completeness_check)
            
            self.logger.info(f"Data quality validation completed: {len(results)} issues found")
            return results
            
        except Exception as e:
            self.logger.error(f"Error validating data quality: {str(e)}")
            return [ValidationResult(
                is_valid=False,
                message=f"Data quality validation failed: {str(e)}",
                severity='error'
            )]
    
    async def validate_migration_batch(self, source_data: pd.DataFrame, 
                                     migrated_data: pd.DataFrame,
                                     mapping_rules: Dict[str, Any]) -> List[ValidationResult]:
        """
        Validate a batch of migrated data against source data.
        
        Args:
            source_data: Original source data
            migrated_data: Data after migration
            mapping_rules: Applied mapping rules
        
        Returns:
            List of validation results
        """
        self.logger.info(f"Validating migration batch: {len(source_data)} -> {len(migrated_data)} records")
        results = []
        
        try:
            # Check record count consistency
            if len(source_data) != len(migrated_data):
                results.append(ValidationResult(
                    is_valid=False,
                    message=f"Record count mismatch: source={len(source_data)}, migrated={len(migrated_data)}",
                    severity='error',
                    affected_records=abs(len(source_data) - len(migrated_data))
                ))
            
            # Validate data transformations
            transformation_results = await self._validate_transformations(
                source_data, migrated_data, mapping_rules
            )
            results.extend(transformation_results)
            
            # Check for data loss
            data_loss_check = self._check_data_loss(source_data, migrated_data, mapping_rules)
            results.extend(data_loss_check)
            
            # Validate business rules
            business_rules_check = self._validate_business_rules(migrated_data)
            results.extend(business_rules_check)
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error validating migration batch: {str(e)}")
            return [ValidationResult(
                is_valid=False,
                message=f"Migration batch validation failed: {str(e)}",
                severity='error'
            )]
    
    def _validate_transformation(self, transformation: str) -> ValidationResult:
        """Validate transformation syntax and safety"""
        try:
            # Basic syntax validation
            if not transformation or transformation.strip() == "":
                return ValidationResult(
                    is_valid=False,
                    message="Empty transformation rule",
                    severity='error'
                )
            
            # Check for dangerous operations
            dangerous_patterns = ['eval(', 'exec(', '__import__', 'open(', 'file(']
            for pattern in dangerous_patterns:
                if pattern in transformation.lower():
                    return ValidationResult(
                        is_valid=False,
                        message=f"Dangerous operation detected: {pattern}",
                        severity='error'
                    )
            
            return ValidationResult(
                is_valid=True,
                message="Transformation syntax valid",
                severity='info'
            )
            
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                message=f"Transformation validation error: {str(e)}",
                severity='error'
            )
    
    def _has_circular_dependency(self, rule_id: str, rule: Dict, all_rules: Dict) -> bool:
        """Check for circular dependencies in mapping rules"""
        visited = set()
        
        def check_dependencies(current_rule_id, current_rule):
            if current_rule_id in visited:
                return True
            
            visited.add(current_rule_id)
            
            # Check if this rule depends on others
            dependencies = current_rule.get('depends_on', [])
            for dep in dependencies:
                if dep in all_rules:
                    if check_dependencies(dep, all_rules[dep]):
                        return True
            
            visited.remove(current_rule_id)
            return False
        
        return check_dependencies(rule_id, rule)
    
    def _find_orphaned_mappings(self, mapping_rules: Dict) -> List[str]:
        """Find mapping rules that reference non-existent dependencies"""
        orphaned = []
        all_rule_ids = set(mapping_rules.keys())
        
        for rule_id, rule in mapping_rules.items():
            dependencies = rule.get('depends_on', [])
            for dep in dependencies:
                if dep not in all_rule_ids:
                    orphaned.append(rule_id)
                    break
        
        return orphaned
    
    def _check_null_values(self, data: pd.DataFrame) -> List[ValidationResult]:
        """Check for excessive null values"""
        results = []
        
        for column in data.columns:
            null_percentage = data[column].isnull().sum() / len(data)
            if null_percentage > self.quality_thresholds['null_percentage']:
                results.append(ValidationResult(
                    is_valid=False,
                    message=f"Column '{column}' has {null_percentage:.2%} null values (threshold: {self.quality_thresholds['null_percentage']:.2%})",
                    severity='warning',
                    affected_records=int(data[column].isnull().sum()),
                    details={'column': column, 'null_percentage': null_percentage}
                ))
        
        return results
    
    def _check_duplicates(self, data: pd.DataFrame) -> List[ValidationResult]:
        """Check for excessive duplicate records"""
        results = []
        
        duplicate_count = data.duplicated().sum()
        duplicate_percentage = duplicate_count / len(data)
        
        if duplicate_percentage > self.quality_thresholds['duplicate_percentage']:
            results.append(ValidationResult(
                is_valid=False,
                message=f"Found {duplicate_percentage:.2%} duplicate records (threshold: {self.quality_thresholds['duplicate_percentage']:.2%})",
                severity='warning',
                affected_records=duplicate_count,
                details={'duplicate_percentage': duplicate_percentage}
            ))
        
        return results
    
    def _check_data_types(self, data: pd.DataFrame) -> List[ValidationResult]:
        """Check for data type inconsistencies"""
        results = []
        
        for column in data.columns:
            # Check for mixed types in object columns
            if data[column].dtype == 'object':
                unique_types = set(type(x).__name__ for x in data[column].dropna().unique())
                if len(unique_types) > 1:
                    results.append(ValidationResult(
                        is_valid=False,
                        message=f"Column '{column}' has mixed data types: {unique_types}",
                        severity='warning',
                        details={'column': column, 'types': list(unique_types)}
                    ))
        
        return results
    
    def _check_outliers(self, data: pd.DataFrame) -> List[ValidationResult]:
        """Check for statistical outliers in numeric columns"""
        results = []
        
        numeric_columns = data.select_dtypes(include=['number']).columns
        
        for column in numeric_columns:
            if data[column].std() > 0:  # Avoid division by zero
                z_scores = abs((data[column] - data[column].mean()) / data[column].std())
                outlier_count = (z_scores > self.quality_thresholds['outlier_threshold']).sum()
                
                if outlier_count > 0:
                    outlier_percentage = outlier_count / len(data)
                    results.append(ValidationResult(
                        is_valid=True,
                        message=f"Column '{column}' has {outlier_count} outliers ({outlier_percentage:.2%})",
                        severity='info',
                        affected_records=outlier_count,
                        details={'column': column, 'outlier_count': outlier_count}
                    ))
        
        return results
    
    def _check_referential_integrity(self, data: pd.DataFrame, rules: Dict) -> List[ValidationResult]:
        """Check referential integrity constraints"""
        results = []
        
        # Implementation depends on specific referential integrity rules
        # This is a placeholder for custom business logic
        
        return results
    
    def _check_data_completeness(self, data: pd.DataFrame) -> List[ValidationResult]:
        """Check overall data completeness"""
        results = []
        
        total_cells = data.size
        null_cells = data.isnull().sum().sum()
        completeness = (total_cells - null_cells) / total_cells
        
        if completeness < 0.95:  # 95% completeness threshold
            results.append(ValidationResult(
                is_valid=False,
                message=f"Data completeness is {completeness:.2%} (below 95% threshold)",
                severity='warning',
                affected_records=null_cells,
                details={'completeness_percentage': completeness}
            ))
        
        return results
    
    async def _validate_transformations(self, source_data: pd.DataFrame, 
                                      migrated_data: pd.DataFrame,
                                      mapping_rules: Dict) -> List[ValidationResult]:
        """Validate that transformations were applied correctly"""
        results = []
        
        # Sample validation - check that required transformations were applied
        # This would be customized based on specific transformation logic
        
        return results
    
    def _check_data_loss(self, source_data: pd.DataFrame, 
                        migrated_data: pd.DataFrame,
                        mapping_rules: Dict) -> List[ValidationResult]:
        """Check for unexpected data loss during migration"""
        results = []
        
        # Check for columns that should have been preserved
        # This would be based on the mapping rules
        
        return results
    
    def _validate_business_rules(self, data: pd.DataFrame) -> List[ValidationResult]:
        """Validate business-specific rules"""
        results = []
        
        # Placeholder for business rule validation
        # Would be customized based on specific business requirements
        
        return results
    
    def generate_validation_report(self, validation_results: List[ValidationResult]) -> Dict[str, Any]:
        """
        Generate a comprehensive validation report.
        
        Args:
            validation_results: List of validation results to summarize
        
        Returns:
            Dictionary containing the validation report
        """
        try:
            report = {
                'timestamp': datetime.now().isoformat(),
                'summary': {
                    'total_checks': len(validation_results),
                    'passed': sum(1 for r in validation_results if r.is_valid),
                    'failed': sum(1 for r in validation_results if not r.is_valid),
                    'errors': sum(1 for r in validation_results if r.severity == 'error'),
                    'warnings': sum(1 for r in validation_results if r.severity == 'warning'),
                    'info': sum(1 for r in validation_results if r.severity == 'info')
                },
                'results': []
            }
            
            # Group results by severity
            for result in validation_results:
                report['results'].append({
                    'is_valid': result.is_valid,
                    'message': result.message,
                    'severity': result.severity,
                    'affected_records': result.affected_records,
                    'details': result.details
                })
            
            # Calculate overall health score
            if report['summary']['total_checks'] > 0:
                passed_ratio = report['summary']['passed'] / report['summary']['total_checks']
                error_penalty = report['summary']['errors'] * 0.2
                warning_penalty = report['summary']['warnings'] * 0.1
                health_score = max(0, (passed_ratio - error_penalty - warning_penalty) * 100)
                report['summary']['health_score'] = round(health_score, 2)
            else:
                report['summary']['health_score'] = 100.0
            
            return report
            
        except Exception as e:
            self.logger.error(f"Error generating validation report: {str(e)}")
            return {
                'timestamp': datetime.now().isoformat(),
                'error': f"Failed to generate report: {str(e)}"
            }
