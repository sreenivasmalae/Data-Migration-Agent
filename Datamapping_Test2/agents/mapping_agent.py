import json
import asyncio
from typing import Dict, List, Any, Optional

from core.config import config
from core.logging_config import logger
from core.ai_client import ai_client

class MappingAgent:
    """Agent responsible for AI-powered mapping using Azure OpenAI"""
    
    def __init__(self):
        self.ai_client = ai_client
        self.max_retries = 3
        self.temperature = 0.1  # Low temperature for deterministic outputs
    
    async def generate_mapping(self, 
                              source_table: str,
                              column_group: List[str],
                              candidate_dest_tables: Dict[str, Dict[str, str]]) -> Dict[str, Any]:
        """
        Generate mapping for a column group using Azure OpenAI
        
        Args:
            source_table: Name of the source table
            column_group: List of column names in the group
            candidate_dest_tables: Dictionary of candidate destination tables with their schemas
            
        Returns:
            Mapping result with destination table, columns, confidence, and rationale
        """
        try:
            logger.info(f"Generating mapping for {source_table}.{column_group}")
            
            if not candidate_dest_tables:
                logger.warning(f"No candidate tables provided for {source_table}.{column_group}")
                return self._create_no_mapping_result(source_table, column_group)
            
            # Create the prompt
            prompt = await self._create_mapping_prompt(source_table, column_group, candidate_dest_tables)
            
            # Call Azure OpenAI
            response = await self._call_openai(prompt)
            
            # Parse and validate response
            mapping_result = await self._parse_mapping_response(response, source_table, column_group)
            
            logger.info(f"Generated mapping with confidence {mapping_result['confidence']}")
            return mapping_result
            
        except Exception as e:
            logger.error(f"Error generating mapping for {source_table}.{column_group}: {e}")
            return self._create_error_mapping_result(source_table, column_group, str(e))
    
    async def _create_mapping_prompt(self, 
                                   source_table: str,
                                   column_group: List[str],
                                   candidate_dest_tables: Dict[str, Dict[str, str]]) -> str:
        """Create the mapping prompt for Azure OpenAI"""
        
        # Format column group information
        column_info = ", ".join([f"{col}" for col in column_group])
        
        # Format candidate tables information
        candidate_info = ""
        for table_name, table_schema in candidate_dest_tables.items():
            columns = ", ".join([f"{col} ({dtype})" for col, dtype in table_schema.items()])
            candidate_info += f"\nTable: {table_name}\nColumns: {columns}\n"
        
        prompt = f"""You are a data migration expert specializing in schema mapping.

Given the following source column group from table '{source_table}':
Columns: {column_info}

And the following candidate destination tables:
{candidate_info}

Your task is to map the source columns to the most appropriate destination table and columns.

Rules:
1. Map each source column to exactly one destination column, or indicate if no mapping is possible
2. Preserve foreign key relationships (like user_id) when needed
3. Consider data type compatibility
4. Use semantic similarity for column matching
5. Assign a confidence score between 0.0 and 1.0
6. Provide a clear rationale for your mapping decisions

Return your response in the following JSON format:
{{
    "source_columns": {json.dumps(column_group)},
    "destination_table": "table_name or null",
    "destination_columns": ["col1", "col2"] or [],
    "column_mappings": {{"source_col": "dest_col"}},
    "transform": "description of any needed transformation or null",
    "confidence": 0.95,
    "rationale": "Explanation of mapping decisions"
}}

Important:
- If no good mapping exists, set destination_table to null and confidence to 0.0
- If only partial mapping is possible, map what you can and explain in rationale
- Consider that foreign keys might need to be added to maintain relationships
- Be conservative with confidence scores - only use >0.8 for very clear mappings"""

        return prompt
    
    async def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API to generate mappings"""
        try:
            response = await self.ai_client.get_completion(prompt)
            logger.debug(f"AI Response received: {response[:500]}...")
            return response
        except Exception as e:
            logger.error(f"Error calling OpenAI API: {e}")
            return self._mock_mapping_response()
    
    def _mock_mapping_response(self) -> str:
        """Return a mock mapping response for fallback"""
        return '''{"source_columns": [], "destination_table": null, "destination_columns": [], "column_mappings": {}, "transform": null, "confidence": 0.0, "rationale": "Mock response due to API error"}'''
    
    async def _parse_mapping_response(self, response: str, source_table: str, column_group: List[str]) -> Dict[str, Any]:
        """Parse and validate the OpenAI response"""
        try:
            # Try to extract JSON from response
            response = response.strip()
            logger.debug(f"Raw AI response for {source_table}: {response}")
            
            # Handle cases where response might have extra text
            if '```json' in response:
                start = response.find('```json') + 7
                end = response.find('```', start)
                response = response[start:end].strip()
            elif '```' in response:
                start = response.find('```') + 3
                end = response.rfind('```')
                response = response[start:end].strip()
            
            logger.debug(f"Extracted JSON for {source_table}: {response}")
            
            # Parse JSON
            mapping_data = json.loads(response)
            
            # Validate required fields
            required_fields = ['source_columns', 'destination_table', 'destination_columns', 
                             'confidence', 'rationale']
            for field in required_fields:
                if field not in mapping_data:
                    raise ValueError(f"Missing required field: {field}")
            
            # Validate data types
            if not isinstance(mapping_data['source_columns'], list):
                mapping_data['source_columns'] = column_group
            
            if not isinstance(mapping_data['confidence'], (int, float)):
                mapping_data['confidence'] = 0.5
            
            # Ensure confidence is between 0 and 1
            mapping_data['confidence'] = max(0.0, min(1.0, float(mapping_data['confidence'])))
            
            # Add default values for optional fields
            if 'column_mappings' not in mapping_data:
                mapping_data['column_mappings'] = {}
            
            if 'transform' not in mapping_data:
                mapping_data['transform'] = None
            
            logger.debug(f"Successfully parsed mapping response")
            return mapping_data
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.error(f"Full raw response: {response}")
            return self._create_fallback_mapping_result(source_table, column_group, response)
        
        except Exception as e:
            logger.error(f"Error parsing mapping response: {e}")
            return self._create_error_mapping_result(source_table, column_group, str(e))
    
    def _create_no_mapping_result(self, source_table: str, column_group: List[str]) -> Dict[str, Any]:
        """Create a result for when no candidate tables are available"""
        return {
            "source_columns": column_group,
            "destination_table": None,
            "destination_columns": [],
            "column_mappings": {},
            "transform": None,
            "confidence": 0.0,
            "rationale": "No candidate destination tables available for mapping"
        }
    
    def _create_error_mapping_result(self, source_table: str, column_group: List[str], error: str) -> Dict[str, Any]:
        """Create a result for when an error occurs"""
        return {
            "source_columns": column_group,
            "destination_table": None,
            "destination_columns": [],
            "column_mappings": {},
            "transform": None,
            "confidence": 0.0,
            "rationale": f"Error occurred during mapping: {error}"
        }
    
    def _create_fallback_mapping_result(self, source_table: str, column_group: List[str], response: str) -> Dict[str, Any]:
        """Create a fallback result when JSON parsing fails"""
        return {
            "source_columns": column_group,
            "destination_table": None,
            "destination_columns": [],
            "column_mappings": {},
            "transform": None,
            "confidence": 0.2,
            "rationale": f"Failed to parse AI response. Raw response: {response[:200]}..."
        }
    
    async def batch_generate_mappings(self, mapping_requests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate mappings for multiple column groups
        
        Args:
            mapping_requests: List of mapping request dictionaries
            
        Returns:
            List of mapping results
        """
        try:
            logger.info(f"Starting batch mapping for {len(mapping_requests)} requests")
            
            # Process requests concurrently (with some rate limiting)
            semaphore = asyncio.Semaphore(3)  # Limit to 3 concurrent requests
            
            async def process_request(request):
                async with semaphore:
                    return await self.generate_mapping(
                        request['source_table'],
                        request['column_group'],
                        request['candidate_dest_tables']
                    )
            
            # Execute all requests
            tasks = [process_request(request) for request in mapping_requests]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Handle any exceptions
            final_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Error in batch request {i}: {result}")
                    final_results.append(self._create_error_mapping_result(
                        mapping_requests[i]['source_table'],
                        mapping_requests[i]['column_group'],
                        str(result)
                    ))
                else:
                    final_results.append(result)
            
            logger.info(f"Completed batch mapping with {len(final_results)} results")
            return final_results
            
        except Exception as e:
            logger.error(f"Error in batch mapping: {e}")
            raise
