import numpy as np
from typing import Dict, List, Any, Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import json

from core.logging_config import logger

class CandidateMatcherAgent:
    """
    Enhanced Agent responsible for intelligently suggesting relevant destination tables 
    for each source table using LLM-powered semantic understanding
    """
    
    def __init__(self, similarity_threshold: float = 0.3, use_llm: bool = True):
        self.similarity_threshold = similarity_threshold
        self.use_llm = use_llm
        self.vectorizer = TfidfVectorizer(stop_words='english', lowercase=True)
        
        # Import AI client here to avoid circular imports
        if self.use_llm:
            try:
                from core.ai_client import ai_client
                self.ai_client = ai_client
                logger.info("LLM-powered semantic matching enabled")
            except ImportError:
                logger.warning("AI client not available, falling back to traditional matching")
                self.use_llm = False
    
    async def find_candidate_tables(self, source_schema: Dict[str, Dict[str, str]], 
                                  destination_schema: Dict[str, Dict[str, str]],
                                  source_table_descriptions: Dict[str, str] = None,
                                  destination_table_descriptions: Dict[str, str] = None) -> Dict[str, List[str]]:
        """
        Find candidate destination tables for each source table using intelligent semantic matching
        
        Args:
            source_schema: Dictionary of source tables and their columns
            destination_schema: Dictionary of destination tables and their columns
            source_table_descriptions: Optional descriptions for source tables
            destination_table_descriptions: Optional descriptions for destination tables
            
        Returns:
            Dictionary mapping source table names to lists of candidate destination tables
        """
        try:
            logger.info("Starting intelligent candidate table matching")
            
            # Store descriptions for use in matching
            self.source_descriptions = source_table_descriptions or {}
            self.destination_descriptions = destination_table_descriptions or {}
            
            candidate_matches = {}
            
            # Use LLM-powered semantic matching if available
            if self.use_llm and hasattr(self, 'ai_client'):
                logger.info("Using LLM-powered semantic matching with table descriptions")
                candidate_matches = await self._llm_semantic_matching(source_schema, destination_schema)
            
            # Fall back to or augment with traditional methods
            if not candidate_matches:
                logger.info("Using traditional similarity-based matching")
                candidate_matches = await self._traditional_matching(source_schema, destination_schema)
            
            logger.info("Completed candidate table matching")
            return candidate_matches
            
        except Exception as e:
            logger.error(f"Error in candidate matching: {e}")
            raise
    
    async def _llm_semantic_matching(self, source_schema: Dict[str, Dict[str, str]], 
                                   destination_schema: Dict[str, Dict[str, str]]) -> Dict[str, List[str]]:
        """
        Use LLM to perform semantic matching between source and destination schemas
        """
        try:
            candidate_matches = {}
            
            # Process each source table
            for source_table, source_columns in source_schema.items():
                logger.info(f"LLM semantic matching for source table: {source_table}")
                
                # Create semantic matching prompt
                prompt = self._create_semantic_matching_prompt(
                    source_table, source_columns, destination_schema
                )
                
                # Get LLM response
                response = await self.ai_client.get_completion(prompt)
                
                # Parse LLM response to extract candidates
                candidates = self._parse_llm_candidates_response(response)
                
                # Validate candidates exist in destination schema
                valid_candidates = [c for c in candidates if c in destination_schema.keys()]
                
                candidate_matches[source_table] = valid_candidates[:5]  # Top 5 candidates
                
                logger.info(f"LLM found {len(valid_candidates)} candidates for {source_table}: {valid_candidates}")
            
            return candidate_matches
            
        except Exception as e:
            logger.error(f"Error in LLM semantic matching: {e}")
            # Fall back to traditional matching
            return await self._traditional_matching(source_schema, destination_schema)
    
    def _create_semantic_matching_prompt(self, source_table: str, source_columns: Dict[str, str], 
                                       destination_schema: Dict[str, Dict[str, str]]) -> str:
        """
        Create a sophisticated prompt for LLM semantic matching including table descriptions
        """
        # Format source table information
        source_info = f"Source Table: '{source_table}'\n"
        source_info += f"Columns: {list(source_columns.keys())}\n"
        source_info += f"Column Types: {source_columns}\n"
        
        # Add source table description if available
        if hasattr(self, 'source_descriptions') and source_table in self.source_descriptions:
            source_info += f"Table Description: {self.source_descriptions[source_table]}\n"
        
        source_info += "\n"
        
        # Format destination schema information
        dest_info = "Available Destination Tables:\n"
        for dest_table, dest_columns in destination_schema.items():
            dest_info += f"- Table: '{dest_table}'\n"
            dest_info += f"  Columns: {list(dest_columns.keys())[:10]}\n"  # Limit to first 10 columns
            if len(list(dest_columns.keys())) > 10:
                dest_info += f"  (showing first 10 of {len(dest_columns)} columns)\n"
            
            # Add destination table description if available
            if hasattr(self, 'destination_descriptions') and dest_table in self.destination_descriptions:
                dest_info += f"  Description: {self.destination_descriptions[dest_table]}\n"
            
            dest_info += "\n"
        
        prompt = f"""You are an expert data migration specialist. Your task is to semantically match a source table to the most appropriate destination tables based on data purpose, domain meaning, and logical relationships - NOT just naming similarities.

{source_info}

{dest_info}

ANALYSIS INSTRUCTIONS:
1. **Semantic Purpose**: What is the business purpose/domain of the source table?
2. **Data Relationships**: What entities and relationships does this data represent?
3. **Column Semantics**: What do the columns actually represent in business terms?
4. **Logical Mapping**: Which destination tables could logically store this type of data?

IMPORTANT MATCHING CRITERIA:
- Focus on DATA MEANING, not just name similarity
- Consider that field names may differ (e.g., 'user_id' → 'account_number')
- Look for semantic equivalence (e.g., 'customer' ↔ 'user', 'phone' ↔ 'contact')
- Consider data relationships and foreign key patterns
- Think about normalized vs denormalized structures
- **TABLE DESCRIPTIONS are VITAL** - use them to understand the true purpose and business context of each table
- The table description provides critical business context that may not be obvious from column names alone

Please provide your top 3-5 destination table candidates ranked by semantic compatibility.

RESPONSE FORMAT (JSON only):
{{
    "analysis": "Brief explanation of the source table's business purpose based on columns and description",
    "candidates": [
        {{
            "table": "destination_table_name",
            "confidence": 0.95,
            "reasoning": "Why this table is semantically appropriate based on purpose, columns, and descriptions"
        }}
    ]
}}"""
        
        return prompt
    
    def _parse_llm_candidates_response(self, response: str) -> List[str]:
        """
        Parse LLM response to extract candidate table names
        """
        try:
            # Try to parse as JSON
            if '{' in response and '}' in response:
                # Extract JSON from response
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                json_str = response[json_start:json_end]
                
                data = json.loads(json_str)
                
                candidates = []
                if 'candidates' in data:
                    for candidate in data['candidates']:
                        if 'table' in candidate:
                            candidates.append(candidate['table'])
                
                return candidates
            
            # Fallback: extract table names mentioned in response
            return self._extract_table_names_from_text(response)
            
        except Exception as e:
            logger.warning(f"Error parsing LLM response: {e}")
            return self._extract_table_names_from_text(response)
    
    def _extract_table_names_from_text(self, text: str) -> List[str]:
        """
        Extract potential table names from free text response
        """
        # Simple pattern matching for table names (adjust based on your naming conventions)
        patterns = [
            r"'([^']+)'",  # Single quoted names
            r'"([^"]+)"',  # Double quoted names
            r'\b([a-zA-Z_][a-zA-Z0-9_]*)\b'  # Identifier patterns
        ]
        
        candidates = []
        for pattern in patterns:
            matches = re.findall(pattern, text.lower())
            candidates.extend(matches)
        
        # Filter out common words and keep only potential table names
        filtered = [c for c in candidates if len(c) > 2 and ('_' in c or c.islower())]
        
        return list(set(filtered))[:5]  # Remove duplicates and limit
    
    async def _traditional_matching(self, source_schema: Dict[str, Dict[str, str]], 
                                  destination_schema: Dict[str, Dict[str, str]]) -> Dict[str, List[str]]:
        """
        Traditional similarity-based matching (fallback method)
        """
        candidate_matches = {}
        
        for source_table, source_columns in source_schema.items():
            logger.info(f"Traditional matching for source table: {source_table}")
            
            # Get candidates using multiple methods
            name_similarity_candidates = await self._match_by_table_name_similarity(
                source_table, destination_schema
            )
            
            column_similarity_candidates = await self._match_by_column_similarity(
                source_columns, destination_schema
            )
            
            heuristic_candidates = await self._match_by_heuristics(
                source_table, source_columns, destination_schema
            )
            
            # Combine and rank candidates
            all_candidates = self._combine_and_rank_candidates([
                name_similarity_candidates,
                column_similarity_candidates,
                heuristic_candidates
            ])
            
            # Take top candidates
            top_candidates = [candidate for candidate, _ in all_candidates[:5]]
            candidate_matches[source_table] = top_candidates
            
            logger.info(f"Traditional matching found {len(top_candidates)} candidates for {source_table}: {top_candidates}")
        
        return candidate_matches
    
    async def _match_by_table_name_similarity(self, source_table: str, 
                                            destination_schema: Dict[str, Dict[str, str]]) -> List[tuple]:
        """Match tables based on name similarity"""
        candidates = []
        
        source_words = self._extract_words_from_name(source_table)
        
        for dest_table in destination_schema.keys():
            dest_words = self._extract_words_from_name(dest_table)
            
            # Calculate similarity
            similarity = self._calculate_word_similarity(source_words, dest_words)
            
            if similarity > self.similarity_threshold:
                candidates.append((dest_table, similarity))
        
        return sorted(candidates, key=lambda x: x[1], reverse=True)
    
    async def _match_by_column_similarity(self, source_columns: Dict[str, str], 
                                        destination_schema: Dict[str, Dict[str, str]]) -> List[tuple]:
        """Match tables based on column similarity"""
        candidates = []
        
        source_column_text = " ".join(source_columns.keys())
        
        for dest_table, dest_columns in destination_schema.items():
            dest_column_text = " ".join(dest_columns.keys())
            
            # Calculate TF-IDF similarity
            try:
                texts = [source_column_text, dest_column_text]
                tfidf_matrix = self.vectorizer.fit_transform(texts)
                similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
                
                if similarity > self.similarity_threshold:
                    candidates.append((dest_table, similarity))
                    
            except Exception as e:
                # Fallback to simple word matching
                similarity = self._calculate_simple_column_similarity(source_columns, dest_columns)
                if similarity > self.similarity_threshold:
                    candidates.append((dest_table, similarity))
        
        return sorted(candidates, key=lambda x: x[1], reverse=True)
    
    async def _match_by_heuristics(self, source_table: str, source_columns: Dict[str, str], 
                                 destination_schema: Dict[str, Dict[str, str]]) -> List[tuple]:
        """Match tables using domain-specific heuristics"""
        candidates = []
        
        # Define domain patterns
        patterns = {
            'user': ['user', 'person', 'customer', 'individual', 'account'],
            'contact': ['contact', 'phone', 'email', 'address', 'communication'],
            'education': ['education', 'school', 'university', 'degree', 'qualification'],
            'employment': ['work', 'job', 'career', 'company', 'employer', 'employment'],
            'financial': ['financial', 'payment', 'transaction', 'money', 'salary', 'income'],
            'location': ['address', 'location', 'place', 'city', 'country', 'region']
        }
        
        # Classify source table
        source_category = self._classify_table(source_table, source_columns, patterns)
        
        for dest_table, dest_columns in destination_schema.items():
            dest_category = self._classify_table(dest_table, dest_columns, patterns)
            
            # Higher score for same category
            if source_category and source_category == dest_category:
                candidates.append((dest_table, 0.8))
            # Check for related categories
            elif self._are_categories_related(source_category, dest_category):
                candidates.append((dest_table, 0.6))
        
        return sorted(candidates, key=lambda x: x[1], reverse=True)
    
    def _extract_words_from_name(self, name: str) -> List[str]:
        """Extract meaningful words from table/column names"""
        # Split on common separators
        words = re.split(r'[_\-\s]+', name.lower())
        
        # Remove common suffixes/prefixes
        cleaned_words = []
        for word in words:
            # Remove common prefixes
            for prefix in ['tbl', 'table', 'col', 'column']:
                if word.startswith(prefix):
                    word = word[len(prefix):]
            
            # Remove common suffixes
            for suffix in ['s', 'es', 'ies']:
                if word.endswith(suffix) and len(word) > 3:
                    word = word[:-len(suffix)]
            
            if word and len(word) > 1:
                cleaned_words.append(word)
        
        return cleaned_words
    
    def _calculate_word_similarity(self, words1: List[str], words2: List[str]) -> float:
        """Calculate similarity between two lists of words"""
        if not words1 or not words2:
            return 0.0
        
        # Jaccard similarity
        set1, set2 = set(words1), set(words2)
        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))
        
        return intersection / union if union > 0 else 0.0
    
    def _calculate_simple_column_similarity(self, columns1: Dict[str, str], columns2: Dict[str, str]) -> float:
        """Simple column similarity calculation"""
        if not columns1 or not columns2:
            return 0.0
        
        # Extract column names
        names1 = set(col.lower() for col in columns1.keys())
        names2 = set(col.lower() for col in columns2.keys())
        
        # Calculate Jaccard similarity
        intersection = len(names1.intersection(names2))
        union = len(names1.union(names2))
        
        return intersection / union if union > 0 else 0.0
    
    def _classify_table(self, table_name: str, columns: Dict[str, str], patterns: Dict[str, List[str]]) -> str:
        """Classify table into a domain category"""
        table_text = (table_name + " " + " ".join(columns.keys())).lower()
        
        category_scores = {}
        
        for category, keywords in patterns.items():
            score = sum(1 for keyword in keywords if keyword in table_text)
            if score > 0:
                category_scores[category] = score
        
        # Return category with highest score
        if category_scores:
            return max(category_scores, key=category_scores.get)
        
        return None
    
    def _are_categories_related(self, cat1: str, cat2: str) -> bool:
        """Check if two categories are related"""
        related_categories = {
            'user': ['contact', 'employment', 'education'],
            'contact': ['user'],
            'education': ['user'],
            'employment': ['user', 'financial'],
            'financial': ['employment'],
            'location': ['contact', 'user']
        }
        
        if not cat1 or not cat2:
            return False
        
        return cat2 in related_categories.get(cat1, [])
    
    def _combine_and_rank_candidates(self, candidate_lists: List[List[tuple]]) -> List[tuple]:
        """Combine multiple candidate lists and create final ranking"""
        combined_scores = {}
        
        # Weight different methods (traditional fallback weights)
        weights = [0.3, 0.4, 0.3]  # name_similarity, column_similarity, heuristics
        
        for i, candidates in enumerate(candidate_lists):
            weight = weights[i] if i < len(weights) else 0.1
            
            for table, score in candidates:
                if table not in combined_scores:
                    combined_scores[table] = 0
                combined_scores[table] += score * weight
        
        # Sort by combined score
        return sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)
