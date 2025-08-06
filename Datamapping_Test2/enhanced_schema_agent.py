"""
Enhanced Schema Ingestion Agent with table description support
"""

import asyncio
from typing import Dict, Any, List, Optional
import pandas as pd
import os
from core.logging_config import logger

class EnhancedSchemaIngestionAgent:
    """Enhanced version with table description support"""
    
    def __init__(self):
        self.table_descriptions = {}
    
    async def ingest_excel_schema_with_descriptions(self, 
                                                   excel_file_path: str,
                                                   table_descriptions: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Ingest Excel schema with optional table descriptions
        
        Args:
            excel_file_path: Path to Excel file
            table_descriptions: Optional descriptions for each sheet/table
        
        Returns:
            Schema with descriptions
        """
        try:
            logger.info(f"Starting enhanced Excel schema ingestion from: {excel_file_path}")
            
            if not os.path.exists(excel_file_path):
                raise FileNotFoundError(f"Excel file not found: {excel_file_path}")
            
            # Read Excel file to get sheet names and schemas
            excel_file = pd.ExcelFile(excel_file_path)
            schemas = {}
            
            for sheet_name in excel_file.sheet_names:
                logger.info(f"Processing sheet: {sheet_name}")
                
                # Read first few rows to determine schema
                df = pd.read_excel(excel_file_path, sheet_name=sheet_name, nrows=5)
                
                # Extract column information
                columns = {}
                for col in df.columns:
                    # Infer data type
                    col_type = str(df[col].dtype)
                    if 'int' in col_type:
                        data_type = 'INTEGER'
                    elif 'float' in col_type:
                        data_type = 'FLOAT'
                    elif 'datetime' in col_type:
                        data_type = 'DATETIME'
                    else:
                        data_type = 'TEXT'
                    
                    columns[col] = data_type
                
                # Build schema with metadata
                schema_info = {
                    'columns': columns,
                    'row_count': len(df),
                    'description': table_descriptions.get(sheet_name, '') if table_descriptions else '',
                    'sample_data': df.head(3).to_dict('records') if len(df) > 0 else []
                }
                
                schemas[sheet_name] = schema_info
                logger.info(f"Extracted {len(columns)} columns from sheet {sheet_name}")
            
            logger.info(f"Successfully ingested enhanced schema from {len(schemas)} sheets")
            return schemas
            
        except Exception as e:
            logger.error(f"Error during enhanced schema ingestion: {e}")
            raise
    
    def get_table_summary(self, schema: Dict[str, Any]) -> str:
        """Generate a summary of the table schema for AI processing"""
        summaries = []
        
        for table_name, table_info in schema.items():
            columns = table_info.get('columns', {})
            description = table_info.get('description', '')
            
            summary = f"Table '{table_name}'"
            if description:
                summary += f" - {description}"
            
            summary += f" has {len(columns)} columns: "
            summary += ", ".join([f"{col}({dtype})" for col, dtype in columns.items()])
            
            summaries.append(summary)
        
        return "\n".join(summaries)
