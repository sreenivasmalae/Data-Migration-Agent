import json
import asyncio
from typing import Dict, List, Any, Optional
from collections import defaultdict

from core.config import config
from core.logging_config import logger
from core.ai_client import ai_client

class OneToManyMappingAgent:
    """Agent responsible for one-to-many column mapping using Azure OpenAI"""
    
    def __init__(self):
        self.ai_client = ai_client
        self.max_retries = 3
        self.temperature = 0.1  # Low temperature for deterministic outputs
    
    async def generate_one_to_many_mappings(self, 
                                          source_schema: Dict[str, Dict[str, str]],
                                          dest_schema: Dict[str, Dict[str, str]],
                                          candidates: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """
        Generate one-to-many mappings where each source column can map to multiple destinations
        
        Args:
            source_schema: Dictionary of source tables and their columns
            dest_schema: Dictionary of destination tables and their columns
            candidates: Dictionary mapping source tables to candidate destination tables
            
        Returns:
            List of mapping results with potential multiple destinations per source column
        """
        try:
            logger.info("Starting one-to-many mapping generation")
            
            all_mappings = []
            
            # Process each source table
            for source_table, table_schema in source_schema.items():
                candidate_tables = candidates.get(source_table, [])
                
                if not candidate_tables:
                    logger.warning(f"No candidates found for table {source_table}")
                    continue
                
                # Filter destination schema to only include candidate tables
                candidate_dest_tables = {
                    table: schema for table, schema in dest_schema.items()
                    if table in candidate_tables
                }
                
                # Process each column in the source table
                for column_name in table_schema.keys():
                    logger.info(f"Processing column {source_table}.{column_name}")
                    
                    # Generate potential mappings for this column to all candidate tables
                    column_mappings = await self._generate_column_to_many_mapping(
                        source_table, column_name, candidate_dest_tables
                    )
                    
                    all_mappings.extend(column_mappings)
            
            logger.info(f"Generated {len(all_mappings)} one-to-many mappings")
            return all_mappings
            
        except Exception as e:
            logger.error(f"Error in one-to-many mapping generation: {e}")
            raise
    
    async def _generate_column_to_many_mapping(self, 
                                             source_table: str,
                                             source_column: str,
                                             candidate_dest_tables: Dict[str, Dict[str, str]]) -> List[Dict[str, Any]]:
        """
        Generate mappings for a single source column to multiple potential destinations
        
        Args:
            source_table: Name of the source table
            source_column: Name of the source column
            candidate_dest_tables: Dictionary of candidate destination tables with their schemas
            
        Returns:
            List of mapping results for this column
        """
        try:
            logger.info(f"Generating one-to-many mapping for {source_table}.{source_column}")
            
            if not candidate_dest_tables:
                return []
            
            # Create the prompt for one-to-many mapping
            prompt = await self._create_one_to_many_prompt(source_table, source_column, candidate_dest_tables)
            
            # Call Azure OpenAI
            response = await self._call_openai(prompt)
            
            # Parse and validate response
            mapping_results = await self._parse_one_to_many_response(response, source_table, source_column)
            
            logger.info(f"Generated {len(mapping_results)} mappings for {source_table}.{source_column}")
            return mapping_results
            
        except Exception as e:
            logger.error(f"Error generating one-to-many mapping for {source_table}.{source_column}: {e}")
            return [self._create_error_mapping_result(source_table, source_column, str(e))]
    
    async def _create_one_to_many_prompt(self, 
                                       source_table: str,
                                       source_column: str,
                                       candidate_dest_tables: Dict[str, Dict[str, str]]) -> str:
        """Create the one-to-many mapping prompt for Azure OpenAI"""
        
        # Format candidate tables information
        candidate_info = ""
        for table_name, table_schema in candidate_dest_tables.items():
            columns = ", ".join([f"{col} ({dtype})" for col, dtype in table_schema.items()])
            candidate_info += f"\nTable: {table_name}\nColumns: {columns}\n"
        
        prompt = f"""You are a data migration expert specializing in one-to-many schema mapping.

Given the source column '{source_column}' from table '{source_table}', analyze which destination tables and columns it should map to.

Destination table candidates:
{candidate_info}

Your task is to identify ALL appropriate mappings for this source column. A single source column can map to multiple destination columns in different tables.

Consider these scenarios:
1. **Primary Key Mapping**: If the source column is a primary key (like 'id', 'student_id'), it might map to primary key columns in multiple tables
2. **Foreign Key Mapping**: The same data might be referenced in multiple tables as foreign keys
3. **Denormalized Data**: The same information might be stored in multiple tables for different purposes
4. **Shared Attributes**: Common attributes like 'name', 'email', 'phone' might exist in multiple tables

Rules:
1. Identify ALL potential destination columns that could receive this source data
2. Assign confidence scores based on semantic similarity and data type compatibility
3. Only include mappings with confidence >= 0.6
4. Consider that one source column can map to multiple destinations
5. Preserve data integrity and referential constraints

Return your response as a JSON array of mapping objects:
[
    {{
        "source_table": "{source_table}",
        "source_columns": ["{source_column}"],
        "destination_table": "dest_table_1",
        "destination_columns": ["dest_column_1"],
        "confidence": 0.95,
        "rationale": "Detailed explanation of why this mapping makes sense",
        "mapping_type": "primary_key|foreign_key|attribute|reference"
    }},
    {{
        "source_table": "{source_table}",
        "source_columns": ["{source_column}"],
        "destination_table": "dest_table_2", 
        "destination_columns": ["dest_column_2"],
        "confidence": 0.85,
        "rationale": "Another detailed explanation",
        "mapping_type": "primary_key|foreign_key|attribute|reference"
    }}
]

Important:
- Return an empty array [] if no good mappings exist (all confidence < 0.6)
- Be thorough - look for all potential destinations, not just the best one
- Consider business logic - the same data might be needed in multiple places
- Use mapping_type to categorize the relationship"""

        return prompt
    
    async def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API to generate mappings"""
        try:
            response = await self.ai_client.get_completion(prompt)
            logger.debug(f"AI Response received: {response[:500]}...")
            return response
        except Exception as e:
            logger.error(f"Error calling OpenAI API: {e}")
            return "[]"  # Return empty array for one-to-many
    
    async def _parse_one_to_many_response(self, response: str, source_table: str, source_column: str) -> List[Dict[str, Any]]:
        """Parse and validate the OpenAI response for one-to-many mapping"""
        try:
            # Try to extract JSON from response
            response = response.strip()
            logger.debug(f"Raw AI response for {source_table}.{source_column}: {response}")
            
            # Handle cases where response might have extra text
            if '```json' in response:
                start = response.find('```json') + 7
                end = response.find('```', start)
                response = response[start:end].strip()
            elif '```' in response:
                start = response.find('```') + 3
                end = response.rfind('```')
                response = response[start:end].strip()
            
            logger.debug(f"Extracted JSON for {source_table}.{source_column}: {response}")
            
            # Parse JSON - expecting an array
            mapping_array = json.loads(response)
            
            if not isinstance(mapping_array, list):
                logger.error(f"Expected array but got {type(mapping_array)}")
                return [self._create_error_mapping_result(source_table, source_column, "Response is not an array")]
            
            # Validate each mapping in the array
            validated_mappings = []
            for i, mapping_data in enumerate(mapping_array):
                try:
                    # Validate required fields
                    required_fields = ['source_table', 'source_columns', 'destination_table', 
                                     'destination_columns', 'confidence', 'rationale']
                    for field in required_fields:
                        if field not in mapping_data:
                            raise ValueError(f"Missing required field: {field}")
                    
                    # Validate data types and constraints
                    confidence = float(mapping_data['confidence'])
                    if not 0.0 <= confidence <= 1.0:
                        raise ValueError(f"Confidence must be between 0.0 and 1.0, got {confidence}")
                    
                    # Only include mappings above threshold
                    if confidence >= 0.6:
                        # Ensure source_columns is a list
                        if not isinstance(mapping_data['source_columns'], list):
                            mapping_data['source_columns'] = [mapping_data['source_columns']]
                        
                        # Ensure destination_columns is a list
                        if not isinstance(mapping_data['destination_columns'], list):
                            mapping_data['destination_columns'] = [mapping_data['destination_columns']]
                        
                        # Add mapping type if not present
                        if 'mapping_type' not in mapping_data:
                            mapping_data['mapping_type'] = 'attribute'
                        
                        validated_mappings.append(mapping_data)
                        logger.debug(f"Validated mapping {i+1}: {mapping_data['destination_table']} (confidence: {confidence})")
                    else:
                        logger.debug(f"Skipping mapping {i+1} due to low confidence: {confidence}")
                
                except (ValueError, TypeError) as e:
                    logger.error(f"Error validating mapping {i+1}: {e}")
                    continue
            
            logger.info(f"Successfully validated {len(validated_mappings)} mappings for {source_table}.{source_column}")
            return validated_mappings
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing error for {source_table}.{source_column}: {e}")
            return [self._create_error_mapping_result(source_table, source_column, f"JSON parsing error: {e}")]
        except Exception as e:
            logger.error(f"Unexpected error parsing response for {source_table}.{source_column}: {e}")
            return [self._create_error_mapping_result(source_table, source_column, f"Parsing error: {e}")]
    
    def _create_error_mapping_result(self, source_table: str, source_column: str, error: str) -> Dict[str, Any]:
        """Create an error result for failed mapping"""
        return {
            "source_table": source_table,
            "source_columns": [source_column],
            "destination_table": None,
            "destination_columns": [],
            "confidence": 0.0,
            "rationale": f"Error occurred during mapping: {error}",
            "mapping_type": "error"
        }
