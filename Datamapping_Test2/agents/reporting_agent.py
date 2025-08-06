"""
Reporting Agent - Generates comprehensive reports on migration progress and results.
Provides detailed analytics and insights about the migration process.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
import json
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import io
import base64
from dataclasses import dataclass

@dataclass
class ReportSection:
    """Represents a section of a migration report"""
    title: str
    content: str
    charts: List[str] = None
    tables: List[pd.DataFrame] = None
    severity: str = 'info'  # 'success', 'warning', 'error', 'info'

class ReportingAgent:
    """
    Agent responsible for generating comprehensive migration reports.
    
    Key responsibilities:
    1. Generate migration progress reports
    2. Create data quality reports
    3. Produce performance analytics
    4. Generate error and exception reports
    5. Create executive summaries
    6. Export reports in multiple formats
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.report_templates = self._load_report_templates()
        self.output_directory = Path(config.get('reports_directory', 'reports'))
        self.output_directory.mkdir(exist_ok=True)
        
        # Configure matplotlib for non-interactive use
        plt.switch_backend('Agg')
        sns.set_style("whitegrid")
    
    def _load_report_templates(self) -> Dict[str, str]:
        """Load report templates"""
        return {
            'migration_summary': '''
            <h2>Migration Summary</h2>
            <p>Migration completed on {timestamp}</p>
            <table>
                <tr><td>Total Records Processed:</td><td>{total_processed}</td></tr>
                <tr><td>Successfully Migrated:</td><td>{total_migrated}</td></tr>
                <tr><td>Failed Records:</td><td>{total_failed}</td></tr>
                <tr><td>Success Rate:</td><td>{success_rate}%</td></tr>
                <tr><td>Duration:</td><td>{duration}</td></tr>
            </table>
            ''',
            'data_quality': '''
            <h2>Data Quality Report</h2>
            <p>Data quality assessment for migrated data</p>
            <h3>Quality Metrics</h3>
            <ul>
                <li>Completeness: {completeness}%</li>
                <li>Accuracy: {accuracy}%</li>
                <li>Consistency: {consistency}%</li>
                <li>Validity: {validity}%</li>
            </ul>
            '''
        }
    
    async def generate_migration_report(self, migration_results: List[Any],
                                      validation_results: List[Any] = None,
                                      performance_metrics: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generate a comprehensive migration report.
        
        Args:
            migration_results: Results from data migration operations
            validation_results: Results from validation checks
            performance_metrics: Performance and timing metrics
        
        Returns:
            Dictionary containing the complete report
        """
        self.logger.info("Generating comprehensive migration report")
        
        try:
            report = {
                'report_id': f"migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                'timestamp': datetime.now().isoformat(),
                'sections': []
            }
            
            # Executive Summary
            exec_summary = await self._generate_executive_summary(
                migration_results, validation_results, performance_metrics
            )
            report['sections'].append(exec_summary)
            
            # Migration Progress Report
            progress_report = await self._generate_progress_report(migration_results)
            report['sections'].append(progress_report)
            
            # Data Quality Report
            if validation_results:
                quality_report = await self._generate_quality_report(validation_results)
                report['sections'].append(quality_report)
            
            # Performance Analytics
            if performance_metrics:
                performance_report = await self._generate_performance_report(performance_metrics)
                report['sections'].append(performance_report)
            
            # Error Analysis
            error_report = await self._generate_error_analysis(migration_results)
            report['sections'].append(error_report)
            
            # Recommendations
            recommendations = await self._generate_recommendations(
                migration_results, validation_results, performance_metrics
            )
            report['sections'].append(recommendations)
            
            # Generate charts and visualizations
            charts = await self._generate_visualizations(migration_results, validation_results)
            report['charts'] = charts
            
            self.logger.info(f"Report generated successfully: {report['report_id']}")
            return report
            
        except Exception as e:
            self.logger.error(f"Error generating migration report: {str(e)}")
            return {
                'report_id': f"error_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                'timestamp': datetime.now().isoformat(),
                'error': f"Report generation failed: {str(e)}"
            }
    
    async def _generate_executive_summary(self, migration_results: List[Any],
                                        validation_results: List[Any],
                                        performance_metrics: Dict[str, Any]) -> ReportSection:
        """Generate executive summary section"""
        try:
            # Calculate overall statistics
            total_processed = sum(getattr(r, 'records_processed', 0) for r in migration_results)
            total_migrated = sum(getattr(r, 'records_migrated', 0) for r in migration_results)
            total_failed = sum(getattr(r, 'records_failed', 0) for r in migration_results)
            
            success_rate = (total_migrated / total_processed * 100) if total_processed > 0 else 0
            
            # Calculate duration
            durations = [getattr(r, 'duration_seconds', 0) for r in migration_results]
            total_duration = sum(durations)
            
            # Overall health assessment
            if success_rate >= 95:
                health_status = "Excellent"
                severity = "success"
            elif success_rate >= 85:
                health_status = "Good"
                severity = "info"
            elif success_rate >= 70:
                health_status = "Fair"
                severity = "warning"
            else:
                health_status = "Poor"
                severity = "error"
            
            summary_content = f"""
            ## Executive Summary
            
            **Migration Status:** {health_status}
            **Overall Success Rate:** {success_rate:.2f}%
            
            ### Key Metrics
            - **Total Records Processed:** {total_processed:,}
            - **Successfully Migrated:** {total_migrated:,}
            - **Failed Records:** {total_failed:,}
            - **Total Duration:** {self._format_duration(total_duration)}
            - **Average Throughput:** {total_migrated / total_duration:.0f} records/second
            
            ### Quality Assessment
            """
            
            if validation_results:
                quality_issues = sum(1 for v in validation_results if not getattr(v, 'is_valid', True))
                summary_content += f"- **Validation Issues:** {quality_issues}\n"
            
            summary_content += f"""
            ### Performance Highlights
            - **Processing Speed:** {total_migrated / total_duration:.0f} records/second
            - **Batch Success Rate:** {len([r for r in migration_results if getattr(r, 'success', False)])} / {len(migration_results)}
            """
            
            return ReportSection(
                title="Executive Summary",
                content=summary_content,
                severity=severity
            )
            
        except Exception as e:
            self.logger.error(f"Error generating executive summary: {str(e)}")
            return ReportSection(
                title="Executive Summary",
                content="Error generating executive summary",
                severity="error"
            )
    
    async def _generate_progress_report(self, migration_results: List[Any]) -> ReportSection:
        """Generate migration progress report section"""
        try:
            # Create progress statistics
            total_batches = len(migration_results)
            successful_batches = sum(1 for r in migration_results if getattr(r, 'success', False))
            failed_batches = total_batches - successful_batches
            
            # Create batch-by-batch breakdown
            batch_data = []
            for i, result in enumerate(migration_results):
                batch_data.append({
                    'Batch': getattr(result, 'batch_id', f'Batch {i+1}'),
                    'Records': getattr(result, 'records_processed', 0),
                    'Migrated': getattr(result, 'records_migrated', 0),
                    'Failed': getattr(result, 'records_failed', 0),
                    'Duration (s)': getattr(result, 'duration_seconds', 0),
                    'Status': 'Success' if getattr(result, 'success', False) else 'Failed'
                })
            
            batch_df = pd.DataFrame(batch_data)
            
            progress_content = f"""
            ## Migration Progress Report
            
            ### Batch Summary
            - **Total Batches:** {total_batches}
            - **Successful Batches:** {successful_batches}
            - **Failed Batches:** {failed_batches}
            - **Batch Success Rate:** {successful_batches / total_batches * 100:.1f}%
            
            ### Performance by Batch
            {batch_df.to_html(index=False, classes='table table-striped')}
            """
            
            return ReportSection(
                title="Migration Progress",
                content=progress_content,
                tables=[batch_df],
                severity="info" if failed_batches == 0 else "warning"
            )
            
        except Exception as e:
            self.logger.error(f"Error generating progress report: {str(e)}")
            return ReportSection(
                title="Migration Progress",
                content="Error generating progress report",
                severity="error"
            )
    
    async def _generate_quality_report(self, validation_results: List[Any]) -> ReportSection:
        """Generate data quality report section"""
        try:
            # Analyze validation results
            total_checks = len(validation_results)
            passed_checks = sum(1 for v in validation_results if getattr(v, 'is_valid', True))
            failed_checks = total_checks - passed_checks
            
            # Group by severity
            errors = [v for v in validation_results if getattr(v, 'severity', '') == 'error']
            warnings = [v for v in validation_results if getattr(v, 'severity', '') == 'warning']
            info = [v for v in validation_results if getattr(v, 'severity', '') == 'info']
            
            # Calculate quality score
            quality_score = (passed_checks / total_checks * 100) if total_checks > 0 else 100
            
            quality_content = f"""
            ## Data Quality Report
            
            ### Quality Score: {quality_score:.1f}%
            
            ### Validation Summary
            - **Total Checks:** {total_checks}
            - **Passed:** {passed_checks}
            - **Failed:** {failed_checks}
            
            ### Issues by Severity
            - **Errors:** {len(errors)}
            - **Warnings:** {len(warnings)}
            - **Information:** {len(info)}
            
            ### Top Quality Issues
            """
            
            # Add top issues
            for error in errors[:5]:  # Top 5 errors
                message = getattr(error, 'message', 'Unknown error')
                affected = getattr(error, 'affected_records', 0)
                quality_content += f"- **Error:** {message} (affects {affected} records)\n"
            
            for warning in warnings[:5]:  # Top 5 warnings
                message = getattr(warning, 'message', 'Unknown warning')
                affected = getattr(warning, 'affected_records', 0)
                quality_content += f"- **Warning:** {message} (affects {affected} records)\n"
            
            severity = "error" if errors else ("warning" if warnings else "success")
            
            return ReportSection(
                title="Data Quality",
                content=quality_content,
                severity=severity
            )
            
        except Exception as e:
            self.logger.error(f"Error generating quality report: {str(e)}")
            return ReportSection(
                title="Data Quality",
                content="Error generating quality report",
                severity="error"
            )
    
    async def _generate_performance_report(self, performance_metrics: Dict[str, Any]) -> ReportSection:
        """Generate performance analytics report"""
        try:
            performance_content = f"""
            ## Performance Analytics
            
            ### System Performance
            - **Peak Memory Usage:** {performance_metrics.get('peak_memory_mb', 'N/A')} MB
            - **Average CPU Usage:** {performance_metrics.get('avg_cpu_percent', 'N/A')}%
            - **Disk I/O:** {performance_metrics.get('disk_io_mb', 'N/A')} MB
            
            ### Processing Performance
            - **Records per Second:** {performance_metrics.get('records_per_second', 'N/A')}
            - **Average Batch Time:** {performance_metrics.get('avg_batch_time', 'N/A')} seconds
            - **Slowest Batch:** {performance_metrics.get('slowest_batch_time', 'N/A')} seconds
            - **Fastest Batch:** {performance_metrics.get('fastest_batch_time', 'N/A')} seconds
            
            ### Resource Utilization
            - **Database Connections:** {performance_metrics.get('db_connections', 'N/A')}
            - **API Calls:** {performance_metrics.get('api_calls', 'N/A')}
            - **File Operations:** {performance_metrics.get('file_operations', 'N/A')}
            """
            
            return ReportSection(
                title="Performance Analytics",
                content=performance_content,
                severity="info"
            )
            
        except Exception as e:
            self.logger.error(f"Error generating performance report: {str(e)}")
            return ReportSection(
                title="Performance Analytics",
                content="Error generating performance report",
                severity="error"
            )
    
    async def _generate_error_analysis(self, migration_results: List[Any]) -> ReportSection:
        """Generate error analysis section"""
        try:
            # Collect all errors
            all_errors = []
            all_warnings = []
            
            for result in migration_results:
                errors = getattr(result, 'errors', [])
                warnings = getattr(result, 'warnings', [])
                batch_id = getattr(result, 'batch_id', 'Unknown')
                
                for error in errors:
                    all_errors.append({'batch': batch_id, 'error': error})
                for warning in warnings:
                    all_warnings.append({'batch': batch_id, 'warning': warning})
            
            # Group errors by type
            error_counts = {}
            for error_info in all_errors:
                error_msg = error_info['error']
                error_type = error_msg.split(':')[0] if ':' in error_msg else error_msg[:50]
                error_counts[error_type] = error_counts.get(error_type, 0) + 1
            
            error_content = f"""
            ## Error Analysis
            
            ### Error Summary
            - **Total Errors:** {len(all_errors)}
            - **Total Warnings:** {len(all_warnings)}
            - **Unique Error Types:** {len(error_counts)}
            
            ### Most Common Errors
            """
            
            # Sort errors by frequency
            sorted_errors = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
            for error_type, count in sorted_errors[:10]:  # Top 10 errors
                error_content += f"- **{error_type}:** {count} occurrences\n"
            
            if all_warnings:
                error_content += "\n### Recent Warnings\n"
                for warning_info in all_warnings[-5:]:  # Last 5 warnings
                    error_content += f"- Batch {warning_info['batch']}: {warning_info['warning']}\n"
            
            severity = "error" if all_errors else ("warning" if all_warnings else "success")
            
            return ReportSection(
                title="Error Analysis",
                content=error_content,
                severity=severity
            )
            
        except Exception as e:
            self.logger.error(f"Error generating error analysis: {str(e)}")
            return ReportSection(
                title="Error Analysis",
                content="Error generating error analysis",
                severity="error"
            )
    
    async def _generate_recommendations(self, migration_results: List[Any],
                                      validation_results: List[Any],
                                      performance_metrics: Dict[str, Any]) -> ReportSection:
        """Generate recommendations section"""
        try:
            recommendations = []
            
            # Performance recommendations
            if performance_metrics:
                avg_batch_time = performance_metrics.get('avg_batch_time', 0)
                if avg_batch_time > 60:  # More than 1 minute per batch
                    recommendations.append("Consider increasing batch size to improve processing speed")
                
                memory_usage = performance_metrics.get('peak_memory_mb', 0)
                if memory_usage > 1000:  # More than 1GB
                    recommendations.append("Consider optimizing memory usage or processing smaller batches")
            
            # Quality recommendations
            if validation_results:
                error_count = sum(1 for v in validation_results if getattr(v, 'severity', '') == 'error')
                if error_count > 0:
                    recommendations.append("Address data quality errors before proceeding with production migration")
                
                warning_count = sum(1 for v in validation_results if getattr(v, 'severity', '') == 'warning')
                if warning_count > 10:
                    recommendations.append("Review and resolve data quality warnings to improve migration reliability")
            
            # Migration recommendations
            failed_batches = sum(1 for r in migration_results if not getattr(r, 'success', False))
            if failed_batches > 0:
                recommendations.append("Implement retry logic for failed batches")
                recommendations.append("Review error logs to identify root causes of batch failures")
            
            # General recommendations
            recommendations.extend([
                "Set up monitoring and alerting for production migrations",
                "Implement incremental migration for large datasets",
                "Create rollback procedures for critical migration failures",
                "Establish data validation checkpoints throughout the migration process"
            ])
            
            recommendations_content = "## Recommendations\n\n"
            for i, rec in enumerate(recommendations, 1):
                recommendations_content += f"{i}. {rec}\n"
            
            return ReportSection(
                title="Recommendations",
                content=recommendations_content,
                severity="info"
            )
            
        except Exception as e:
            self.logger.error(f"Error generating recommendations: {str(e)}")
            return ReportSection(
                title="Recommendations",
                content="Error generating recommendations",
                severity="error"
            )
    
    async def _generate_visualizations(self, migration_results: List[Any],
                                     validation_results: List[Any]) -> List[str]:
        """Generate charts and visualizations"""
        charts = []
        
        try:
            # Migration success rate chart
            success_chart = self._create_success_rate_chart(migration_results)
            if success_chart:
                charts.append(success_chart)
            
            # Processing time trend
            time_chart = self._create_processing_time_chart(migration_results)
            if time_chart:
                charts.append(time_chart)
            
            # Validation results chart
            if validation_results:
                validation_chart = self._create_validation_chart(validation_results)
                if validation_chart:
                    charts.append(validation_chart)
            
        except Exception as e:
            self.logger.error(f"Error generating visualizations: {str(e)}")
        
        return charts
    
    def _create_success_rate_chart(self, migration_results: List[Any]) -> Optional[str]:
        """Create success rate visualization"""
        try:
            # Prepare data
            batch_numbers = list(range(1, len(migration_results) + 1))
            success_rates = []
            
            for result in migration_results:
                processed = getattr(result, 'records_processed', 1)
                migrated = getattr(result, 'records_migrated', 0)
                rate = (migrated / processed * 100) if processed > 0 else 0
                success_rates.append(rate)
            
            # Create chart
            plt.figure(figsize=(10, 6))
            plt.plot(batch_numbers, success_rates, marker='o', linewidth=2, markersize=6)
            plt.title('Migration Success Rate by Batch', fontsize=14, fontweight='bold')
            plt.xlabel('Batch Number')
            plt.ylabel('Success Rate (%)')
            plt.grid(True, alpha=0.3)
            plt.ylim(0, 105)
            
            # Save to base64 string
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return f"data:image/png;base64,{image_base64}"
            
        except Exception as e:
            self.logger.error(f"Error creating success rate chart: {str(e)}")
            return None
    
    def _create_processing_time_chart(self, migration_results: List[Any]) -> Optional[str]:
        """Create processing time trend chart"""
        try:
            # Prepare data
            batch_ids = [getattr(r, 'batch_id', f'Batch {i+1}') for i, r in enumerate(migration_results)]
            durations = [getattr(r, 'duration_seconds', 0) for r in migration_results]
            
            # Create chart
            plt.figure(figsize=(12, 6))
            bars = plt.bar(range(len(batch_ids)), durations, alpha=0.7, color='steelblue')
            plt.title('Processing Time by Batch', fontsize=14, fontweight='bold')
            plt.xlabel('Batch')
            plt.ylabel('Duration (seconds)')
            plt.xticks(range(len(batch_ids)), [f'B{i+1}' for i in range(len(batch_ids))], rotation=45)
            
            # Add value labels on bars
            for bar, duration in zip(bars, durations):
                height = bar.get_height()
                plt.text(bar.get_x() + bar.get_width()/2., height + 0.01,
                        f'{duration:.1f}s', ha='center', va='bottom')
            
            plt.tight_layout()
            
            # Save to base64 string
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return f"data:image/png;base64,{image_base64}"
            
        except Exception as e:
            self.logger.error(f"Error creating processing time chart: {str(e)}")
            return None
    
    def _create_validation_chart(self, validation_results: List[Any]) -> Optional[str]:
        """Create validation results pie chart"""
        try:
            # Count by severity
            severity_counts = {'error': 0, 'warning': 0, 'info': 0, 'success': 0}
            
            for result in validation_results:
                if getattr(result, 'is_valid', True):
                    severity_counts['success'] += 1
                else:
                    severity = getattr(result, 'severity', 'error')
                    severity_counts[severity] += 1
            
            # Filter out zero counts
            filtered_counts = {k: v for k, v in severity_counts.items() if v > 0}
            
            if not filtered_counts:
                return None
            
            # Create pie chart
            plt.figure(figsize=(8, 8))
            colors = {'error': '#ff4444', 'warning': '#ffaa00', 'info': '#0088cc', 'success': '#00aa44'}
            chart_colors = [colors[k] for k in filtered_counts.keys()]
            
            plt.pie(filtered_counts.values(), labels=filtered_counts.keys(), 
                   autopct='%1.1f%%', colors=chart_colors, startangle=90)
            plt.title('Validation Results Distribution', fontsize=14, fontweight='bold')
            
            # Save to base64 string
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return f"data:image/png;base64,{image_base64}"
            
        except Exception as e:
            self.logger.error(f"Error creating validation chart: {str(e)}")
            return None
    
    def _format_duration(self, seconds: float) -> str:
        """Format duration in human-readable format"""
        if seconds < 60:
            return f"{seconds:.1f} seconds"
        elif seconds < 3600:
            minutes = seconds / 60
            return f"{minutes:.1f} minutes"
        else:
            hours = seconds / 3600
            return f"{hours:.1f} hours"
    
    async def export_report(self, report: Dict[str, Any], 
                           format_type: str = 'html',
                           filename: Optional[str] = None) -> str:
        """
        Export report to specified format.
        
        Args:
            report: Report dictionary to export
            format_type: Export format ('html', 'pdf', 'json', 'excel')
            filename: Optional custom filename
        
        Returns:
            Path to exported file
        """
        try:
            if not filename:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"migration_report_{timestamp}.{format_type}"
            
            filepath = self.output_directory / filename
            
            if format_type == 'html':
                html_content = self._generate_html_report(report)
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(html_content)
            
            elif format_type == 'json':
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(report, f, indent=2, default=str)
            
            elif format_type == 'excel':
                self._export_excel_report(report, filepath)
            
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
            
            self.logger.info(f"Report exported to: {filepath}")
            return str(filepath)
            
        except Exception as e:
            self.logger.error(f"Error exporting report: {str(e)}")
            raise
    
    def _generate_html_report(self, report: Dict[str, Any]) -> str:
        """Generate HTML version of the report"""
        html_template = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Data Migration Report</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; }
                .header { background-color: #f8f9fa; padding: 20px; border-radius: 5px; }
                .section { margin: 20px 0; padding: 15px; border-left: 4px solid #007bff; }
                .success { border-left-color: #28a745; }
                .warning { border-left-color: #ffc107; }
                .error { border-left-color: #dc3545; }
                table { border-collapse: collapse; width: 100%; }
                th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                th { background-color: #f2f2f2; }
                .chart { text-align: center; margin: 20px 0; }
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Data Migration Report</h1>
                <p><strong>Report ID:</strong> {report_id}</p>
                <p><strong>Generated:</strong> {timestamp}</p>
            </div>
            {sections}
            {charts}
        </body>
        </html>
        """
        
        # Generate sections HTML
        sections_html = ""
        for section in report.get('sections', []):
            section_class = f"section {section.severity}"
            sections_html += f'<div class="{section_class}"><h2>{section.title}</h2>{section.content}</div>'
        
        # Generate charts HTML
        charts_html = ""
        for chart in report.get('charts', []):
            charts_html += f'<div class="chart"><img src="{chart}" alt="Chart" style="max-width: 100%;"></div>'
        
        return html_template.format(
            report_id=report.get('report_id', 'Unknown'),
            timestamp=report.get('timestamp', 'Unknown'),
            sections=sections_html,
            charts=charts_html
        )
    
    def _export_excel_report(self, report: Dict[str, Any], filepath: Path):
        """Export report to Excel format"""
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # Summary sheet
            summary_data = {
                'Metric': ['Report ID', 'Generated', 'Sections'],
                'Value': [
                    report.get('report_id', 'Unknown'),
                    report.get('timestamp', 'Unknown'),
                    len(report.get('sections', []))
                ]
            }
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='Summary', index=False)
            
            # Sections sheet
            sections_data = []
            for section in report.get('sections', []):
                sections_data.append({
                    'Title': section.title,
                    'Severity': section.severity,
                    'Content': section.content[:500] + '...' if len(section.content) > 500 else section.content
                })
            
            if sections_data:
                sections_df = pd.DataFrame(sections_data)
                sections_df.to_excel(writer, sheet_name='Sections', index=False)
    
    async def schedule_recurring_report(self, schedule: str, 
                                      report_config: Dict[str, Any]) -> str:
        """
        Schedule recurring report generation.
        
        Args:
            schedule: Cron-like schedule string
            report_config: Configuration for report generation
        
        Returns:
            Schedule ID for the recurring report
        """
        # Placeholder for scheduling functionality
        # Would integrate with a job scheduler like Celery or APScheduler
        schedule_id = f"schedule_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        self.logger.info(f"Scheduled recurring report: {schedule_id}")
        return schedule_id
