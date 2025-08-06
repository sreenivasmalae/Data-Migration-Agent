import pandas as pd
import json
import os
from typing import Dict, Any, Optional, Union
from pathlib import Path

from core.logging_config import logger
from core.database import db_manager
from core.schema_cache import schema_cache
from core.config import config

class SchemaIngestionAgent:
    """Agent responsible for reading and parsing Excel files and destination schemas"""
    
    def __init__(self):
        self.source_schema = {}
        self.destination_schema = {}
    
    async def ingest_excel_schema(self, excel_path: str) -> Dict[str, Dict[str, str]]:
        """
        Read and parse Excel file to extract schema information
        
        Args:
            excel_path: Path to the Excel file
            
        Returns:
            Dictionary containing source schema with table names and column types
        """
        try:
            logger.info(f"Starting Excel schema ingestion from: {excel_path}")
            
            if not os.path.exists(excel_path):
                raise FileNotFoundError(f"Excel file not found: {excel_path}")
            
            # Read all sheets from Excel file
            excel_data = pd.read_excel(excel_path, sheet_name=None, nrows=5)  # Read only first 5 rows for schema detection
            
            source_schema = {}
            
            for sheet_name, df in excel_data.items():
                logger.info(f"Processing sheet: {sheet_name}")
                
                # Get column names and infer data types
                schema = self._infer_column_types(df)
                source_schema[sheet_name] = schema
                
                logger.info(f"Extracted {len(schema)} columns from sheet {sheet_name}")
            
            self.source_schema = source_schema
            logger.info(f"Successfully ingested schema from {len(source_schema)} sheets")
            
            return source_schema
            
        except Exception as e:
            logger.error(f"Error ingesting Excel schema: {e}")
            raise
    
    def _infer_column_types(self, df: pd.DataFrame) -> Dict[str, str]:
        """
        Infer column data types using pandas and heuristics
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Dictionary mapping column names to inferred types
        """
        schema = {}
        
        for column in df.columns:
            # Clean column name
            clean_column = str(column).strip()
            
            # Get the pandas dtype
            dtype = df[column].dtype
            
            # Convert pandas dtype to simplified type
            if pd.api.types.is_integer_dtype(dtype):
                schema[clean_column] = "int"
            elif pd.api.types.is_float_dtype(dtype):
                schema[clean_column] = "float"
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                schema[clean_column] = "datetime"
            elif pd.api.types.is_bool_dtype(dtype):
                schema[clean_column] = "boolean"
            else:
                # Use heuristics for string columns
                sample_values = df[column].dropna().astype(str).str.strip()
                
                if len(sample_values) > 0:
                    # Check if it looks like an ID field
                    if any(keyword in clean_column.lower() for keyword in ['id', 'key', 'ref']):
                        schema[clean_column] = "int"
                    # Check if it looks like an email
                    elif sample_values.str.contains('@').any():
                        schema[clean_column] = "email"
                    # Check if it looks like a phone number
                    elif sample_values.str.match(r'^[\+]?[\d\-\(\)\s]+$').any():
                        schema[clean_column] = "phone"
                    # Check for long text fields
                    elif sample_values.str.len().max() > 100:
                        schema[clean_column] = "text"
                    else:
                        schema[clean_column] = "string"
                else:
                    schema[clean_column] = "string"
        
        return schema
    
    async def ingest_destination_schema(self, schema_source: Union[str, Dict[str, Any]]) -> Dict[str, Dict[str, str]]:
        """
        Extract destination schema from JSON file or database
        
        Args:
            schema_source: Path to JSON file, database connection string, or schema dict
            
        Returns:
            Dictionary containing destination schema
        """
        try:
            logger.info(f"Starting destination schema ingestion from: {schema_source}")
            
            destination_schema = {}
            
            if isinstance(schema_source, dict):
                # Direct schema dictionary
                destination_schema = schema_source
            elif isinstance(schema_source, str):
                if schema_source.endswith('.json'):
                    # JSON file path
                    destination_schema = await self._load_json_schema(schema_source)
                else:
                    # Assume it's a database connection string
                    destination_schema = await self._load_database_schema(schema_source)
            else:
                raise ValueError(f"Unsupported schema source type: {type(schema_source)}")
            
            self.destination_schema = destination_schema
            logger.info(f"Successfully ingested destination schema with {len(destination_schema)} tables")
            
            return destination_schema
            
        except Exception as e:
            logger.error(f"Error ingesting destination schema: {e}")
            raise
    
    async def _load_json_schema(self, json_path: str) -> Dict[str, Dict[str, str]]:
        """Load schema from JSON file"""
        if not os.path.exists(json_path):
            raise FileNotFoundError(f"JSON schema file not found: {json_path}")
        
        with open(json_path, 'r') as f:
            schema = json.load(f)
        
        logger.info(f"Loaded schema from JSON file: {json_path}")
        return schema
    
    async def _load_database_schema(self, connection_string: str) -> Dict[str, Dict[str, str]]:
        """Load schema from database using SQLAlchemy"""
        try:
            # Use the database manager to get schema
            schema = db_manager.get_all_tables()
            logger.info(f"Loaded schema from database with {len(schema)} tables")
            return schema
        except Exception as e:
            logger.error(f"Error loading database schema: {e}")
            raise
    
    async def extract_destination_schema_with_metadata(self, connection_string: str = None) -> Dict[str, Any]:
        """
        Extract destination schema with table descriptions and metadata from Azure SQL Server
        
        Args:
            connection_string: Database connection string (optional, uses config if not provided)
            
        Returns:
            Dictionary containing detailed schema with descriptions
        """
        if not connection_string:
            connection_string = config.dest_db_connection_string()
        
        if not connection_string:
            logger.warning("No destination database connection string available")
            return {}
        
        try:
            # Import here to handle missing pyodbc gracefully
            from sqlalchemy import create_engine, text, MetaData
            from sqlalchemy.exc import SQLAlchemyError
            
            engine = create_engine(connection_string, echo=False)
            schema = {}
            
            with engine.connect() as connection:
                # Get all tables with descriptions
                tables_query = text("""
                    SELECT 
                        t.TABLE_NAME,
                        t.TABLE_SCHEMA,
                        CAST(ep.value AS NVARCHAR(MAX)) as TABLE_DESCRIPTION
                    FROM INFORMATION_SCHEMA.TABLES t
                    LEFT JOIN sys.tables st ON st.name = t.TABLE_NAME
                    LEFT JOIN sys.extended_properties ep ON ep.major_id = st.object_id 
                        AND ep.minor_id = 0 
                        AND ep.name = 'MS_Description'
                    WHERE t.TABLE_TYPE = 'BASE TABLE'
                    ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
                """)
                
                tables_result = connection.execute(tables_query)
                tables_info = tables_result.fetchall()
                
                logger.info(f"Found {len(tables_info)} tables in destination database")
                
                for table_row in tables_info:
                    table_name = table_row[0]
                    table_schema = table_row[1] 
                    table_description = table_row[2] or "No description available"
                    
                    full_table_name = f"{table_schema}.{table_name}" if table_schema != 'dbo' else table_name
                    
                    # Get columns with descriptions
                    columns_query = text("""
                        SELECT 
                            c.COLUMN_NAME,
                            c.DATA_TYPE,
                            c.IS_NULLABLE,
                            c.COLUMN_DEFAULT,
                            c.CHARACTER_MAXIMUM_LENGTH,
                            CAST(ep.value AS NVARCHAR(MAX)) as COLUMN_DESCRIPTION
                        FROM INFORMATION_SCHEMA.COLUMNS c
                        LEFT JOIN sys.columns sc ON sc.name = c.COLUMN_NAME
                        LEFT JOIN sys.tables st ON st.object_id = sc.object_id AND st.name = c.TABLE_NAME
                        LEFT JOIN sys.extended_properties ep ON ep.major_id = sc.object_id 
                            AND ep.minor_id = sc.column_id 
                            AND ep.name = 'MS_Description'
                        WHERE c.TABLE_NAME = :table_name
                            AND c.TABLE_SCHEMA = :table_schema
                        ORDER BY c.ORDINAL_POSITION
                    """)
                    
                    columns_result = connection.execute(columns_query, {
                        'table_name': table_name,
                        'table_schema': table_schema
                    })
                    columns_info = columns_result.fetchall()
                    
                    table_columns = {}
                    for col_row in columns_info:
                        col_name = col_row[0]
                        col_type = col_row[1]
                        is_nullable = col_row[2]
                        col_default = col_row[3]
                        max_length = col_row[4]
                        col_description = col_row[5] or "No description available"
                        
                        # Build detailed column info
                        column_info = {
                            "type": self._map_sql_type_to_python(col_type),
                            "sql_type": col_type,
                            "nullable": is_nullable == "YES",
                            "default": col_default,
                            "max_length": max_length,
                            "description": col_description
                        }
                        
                        table_columns[col_name] = column_info
                    
                    schema[full_table_name] = {
                        "columns": table_columns,
                        "description": table_description,
                        "schema": table_schema,
                        "table_name": table_name,
                        "column_count": len(table_columns)
                    }
                    
                    logger.info(f"Processed table: {full_table_name} ({len(table_columns)} columns)")
            
            logger.info(f"Successfully extracted schema for {len(schema)} tables")
            return {"destination_schema": schema}
            
        except Exception as e:
            logger.error(f"Error extracting destination schema: {str(e)}")
            return {"destination_schema": {}}
    
    def _map_sql_type_to_python(self, sql_type: str) -> str:
        """Map SQL Server data types to Python/generic types"""
        sql_type = sql_type.lower()
        
        type_mapping = {
            'int': 'int',
            'bigint': 'int',
            'smallint': 'int',
            'tinyint': 'int',
            'float': 'float',
            'real': 'float',
            'decimal': 'float',
            'numeric': 'float',
            'money': 'float',
            'smallmoney': 'float',
            'varchar': 'string',
            'nvarchar': 'string',
            'char': 'string',
            'nchar': 'string',
            'text': 'text',
            'ntext': 'text',
            'datetime': 'datetime',
            'datetime2': 'datetime',
            'date': 'date',
            'time': 'time',
            'timestamp': 'datetime',
            'bit': 'boolean',
            'uniqueidentifier': 'string',
            'xml': 'text',
            'binary': 'binary',
            'varbinary': 'binary',
            'image': 'binary'
        }
        
        return type_mapping.get(sql_type, 'string')
    
    async def get_destination_schema_cached(self, use_cache: bool = True) -> Dict[str, Any]:
        """
        Get destination schema with caching support
        
        Args:
            use_cache: Whether to use cached schema if available
            
        Returns:
            Dictionary containing destination schema with metadata
        """
        connection_string = config.dest_db_connection_string()
        
        if not connection_string:
            logger.warning("No destination database connection string available")
            return {}
        
        # Try to get from cache first
        if use_cache:
            cached_schema = schema_cache.get_cached_schema(connection_string)
            if cached_schema:
                logger.info("Using cached destination schema")
                return cached_schema
        
        # If not cached or cache disabled, fetch fresh schema
        logger.info("Fetching fresh destination schema from database")
        schema_data = await self.extract_destination_schema_with_metadata(connection_string)
        
        # Cache the result
        if schema_data and use_cache:
            schema_cache.cache_schema(connection_string, schema_data)
        
        return schema_data
    
    async def get_combined_schema(self) -> Dict[str, Any]:
        """
        Get combined source and destination schemas
        
        Returns:
            Dictionary with both source and destination schemas
        """
        return {
            "source_schema": self.source_schema,
            "destination_schema": self.destination_schema
        }
    
    def save_schema(self, output_path: str):
        """Save the combined schema to a JSON file"""
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            combined_schema = {
                "source_schema": self.source_schema,
                "destination_schema": self.destination_schema
            }
            
            with open(output_path, 'w') as f:
                json.dump(combined_schema, f, indent=2)
            
            logger.info(f"Schema saved to: {output_path}")
            
        except Exception as e:
            logger.error(f"Error saving schema: {e}")
            raise
