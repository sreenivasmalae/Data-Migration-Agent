from typing import Dict, List, Any
import re

from core.logging_config import logger

class ColumnGrouperAgent:
    """Agent responsible for grouping columns based on semantic meaning"""
    
    def __init__(self):
        # Define semantic patterns for grouping
        self.semantic_patterns = {
            'identity': {
                'keywords': ['id', 'key', 'ref', 'uuid', 'guid', 'identifier'],
                'patterns': [r'.*_id$', r'.*id$', r'.*key$', r'.*ref$']
            },
            'personal_info': {
                'keywords': ['name', 'first', 'last', 'middle', 'full', 'title', 'gender', 'age', 'birth', 'dob'],
                'patterns': [r'.*name.*', r'.*birth.*', r'.*age.*']
            },
            'contact': {
                'keywords': ['phone', 'email', 'mobile', 'telephone', 'contact', 'fax'],
                'patterns': [r'.*phone.*', r'.*email.*', r'.*contact.*', r'.*mobile.*']
            },
            'address': {
                'keywords': ['address', 'street', 'city', 'state', 'zip', 'postal', 'country', 'region', 'location'],
                'patterns': [r'.*address.*', r'.*street.*', r'.*city.*', r'.*zip.*', r'.*postal.*']
            },
            'education': {
                'keywords': ['education', 'degree', 'university', 'college', 'school', 'qualification', 'major', 'gpa'],
                'patterns': [r'.*education.*', r'.*degree.*', r'.*university.*', r'.*school.*']
            },
            'employment': {
                'keywords': ['job', 'work', 'company', 'employer', 'position', 'title', 'department', 'salary', 'experience'],
                'patterns': [r'.*job.*', r'.*work.*', r'.*company.*', r'.*salary.*', r'.*position.*']
            },
            'financial': {
                'keywords': ['amount', 'cost', 'price', 'salary', 'income', 'payment', 'transaction', 'balance', 'currency'],
                'patterns': [r'.*amount.*', r'.*cost.*', r'.*price.*', r'.*salary.*', r'.*income.*']
            },
            'temporal': {
                'keywords': ['date', 'time', 'timestamp', 'created', 'updated', 'modified', 'start', 'end', 'duration'],
                'patterns': [r'.*date.*', r'.*time.*', r'.*created.*', r'.*updated.*', r'.*_at$', r'.*_on$']
            }
        }
    
    async def group_columns(self, table_name: str, table_schema: Dict[str, str]) -> List[List[str]]:
        """
        Group columns in a table based on semantic meaning
        
        Args:
            table_name: Name of the table
            table_schema: Dictionary mapping column names to types
            
        Returns:
            List of column groups, where each group is a list of column names
        """
        try:
            logger.info(f"Starting column grouping for table: {table_name}")
            
            if not table_schema:
                logger.warning(f"No columns found for table {table_name}")
                return []
            
            # Classify each column
            column_classifications = {}
            for column_name, column_type in table_schema.items():
                classification = await self._classify_column(column_name, column_type)
                column_classifications[column_name] = classification
            
            # Group columns by classification
            groups = self._create_groups(column_classifications)
            
            # Post-process groups to ensure logical grouping
            final_groups = await self._post_process_groups(groups, table_schema)
            
            logger.info(f"Created {len(final_groups)} column groups for table {table_name}")
            for i, group in enumerate(final_groups):
                logger.info(f"  Group {i+1}: {group}")
            
            return final_groups
            
        except Exception as e:
            logger.error(f"Error grouping columns for table {table_name}: {e}")
            raise
    
    async def _classify_column(self, column_name: str, column_type: str) -> str:
        """
        Classify a single column into a semantic category
        
        Args:
            column_name: Name of the column
            column_type: Data type of the column
            
        Returns:
            Semantic category of the column
        """
        column_lower = column_name.lower().strip()
        
        # Check each semantic pattern
        for category, patterns in self.semantic_patterns.items():
            # Check keywords
            for keyword in patterns['keywords']:
                if keyword in column_lower:
                    return category
            
            # Check regex patterns
            for pattern in patterns['patterns']:
                if re.match(pattern, column_lower):
                    return category
        
        # Type-based classification fallback
        if column_type in ['int', 'integer'] and any(key in column_lower for key in ['id', 'key', 'ref']):
            return 'identity'
        elif column_type in ['datetime', 'timestamp', 'date']:
            return 'temporal'
        elif column_type in ['float', 'decimal', 'money'] and any(key in column_lower for key in ['amount', 'cost', 'price']):
            return 'financial'
        elif 'email' in column_type:
            return 'contact'
        elif 'phone' in column_type:
            return 'contact'
        
        # Default classification
        return 'general'
    
    def _create_groups(self, column_classifications: Dict[str, str]) -> Dict[str, List[str]]:
        """
        Create initial groups based on classifications
        
        Args:
            column_classifications: Dictionary mapping column names to categories
            
        Returns:
            Dictionary mapping categories to lists of column names
        """
        groups = {}
        
        for column, category in column_classifications.items():
            if category not in groups:
                groups[category] = []
            groups[category].append(column)
        
        return groups
    
    async def _post_process_groups(self, groups: Dict[str, List[str]], 
                                 table_schema: Dict[str, str]) -> List[List[str]]:
        """
        Post-process groups to ensure logical grouping and handle edge cases
        
        Args:
            groups: Dictionary mapping categories to column lists
            table_schema: Original table schema
            
        Returns:
            Final list of column groups
        """
        final_groups = []
        
        # Process each category
        for category, columns in groups.items():
            if category == 'identity':
                # Keep identity columns separate or merge with main entity
                if len(columns) == 1:
                    # Single ID column - it might belong with other groups
                    primary_id = columns[0]
                    # Add to the largest non-identity group or keep separate
                    largest_group = max([g for cat, g in groups.items() if cat != 'identity'], 
                                      key=len, default=[])
                    if largest_group:
                        largest_group.append(primary_id)
                    else:
                        final_groups.append(columns)
                else:
                    # Multiple ID columns - keep separate
                    final_groups.append(columns)
            
            elif category == 'personal_info':
                # Group personal info columns together
                final_groups.append(columns)
            
            elif category == 'contact':
                # Check if we should split contact info
                if len(columns) > 3:
                    # Split into phone and email groups if we have both
                    phone_columns = [col for col in columns if 'phone' in col.lower() or 'mobile' in col.lower()]
                    email_columns = [col for col in columns if 'email' in col.lower()]
                    other_contact = [col for col in columns if col not in phone_columns and col not in email_columns]
                    
                    if phone_columns:
                        final_groups.append(phone_columns)
                    if email_columns:
                        final_groups.append(email_columns)
                    if other_contact:
                        final_groups.append(other_contact)
                else:
                    final_groups.append(columns)
            
            elif category == 'address':
                # Keep address columns together
                final_groups.append(columns)
            
            elif category == 'education':
                # Group education columns
                final_groups.append(columns)
            
            elif category == 'employment':
                # Group employment columns
                final_groups.append(columns)
            
            elif category == 'financial':
                # Keep financial columns together
                final_groups.append(columns)
            
            elif category == 'temporal':
                # Group temporal columns, but consider splitting if too many
                if len(columns) > 4:
                    # Split created/updated vs other dates
                    audit_columns = [col for col in columns if any(word in col.lower() 
                                   for word in ['created', 'updated', 'modified'])]
                    other_temporal = [col for col in columns if col not in audit_columns]
                    
                    if audit_columns:
                        final_groups.append(audit_columns)
                    if other_temporal:
                        final_groups.append(other_temporal)
                else:
                    final_groups.append(columns)
            
            else:  # 'general' and other categories
                # For general columns, try to create smaller logical groups
                if len(columns) > 5:
                    # Split large general groups
                    mid_point = len(columns) // 2
                    final_groups.append(columns[:mid_point])
                    final_groups.append(columns[mid_point:])
                else:
                    final_groups.append(columns)
        
        # Remove empty groups and ensure minimum group size
        final_groups = [group for group in final_groups if group]
        
        # Merge very small groups with similar groups
        final_groups = await self._merge_small_groups(final_groups)
        
        return final_groups
    
    async def _merge_small_groups(self, groups: List[List[str]]) -> List[List[str]]:
        """
        Merge groups that are too small with semantically similar groups
        
        Args:
            groups: List of column groups
            
        Returns:
            Merged groups
        """
        if len(groups) <= 1:
            return groups
        
        # Find groups with only 1 column
        single_column_groups = [i for i, group in enumerate(groups) if len(group) == 1]
        
        for i in reversed(single_column_groups):  # Reverse to maintain indices
            single_group = groups[i]
            column = single_group[0]
            
            # Find the best group to merge with
            best_match_idx = -1
            best_match_score = 0
            
            for j, other_group in enumerate(groups):
                if i == j or len(other_group) == 0:
                    continue
                
                # Calculate semantic similarity
                similarity = self._calculate_group_similarity(column, other_group)
                if similarity > best_match_score:
                    best_match_score = similarity
                    best_match_idx = j
            
            # Merge if we found a good match
            if best_match_idx >= 0 and best_match_score > 0.3:
                groups[best_match_idx].extend(single_group)
                groups.pop(i)
        
        return [group for group in groups if group]  # Remove empty groups
    
    def _calculate_group_similarity(self, column: str, group: List[str]) -> float:
        """
        Calculate semantic similarity between a column and a group of columns
        
        Args:
            column: Single column name
            group: List of column names
            
        Returns:
            Similarity score between 0 and 1
        """
        column_lower = column.lower()
        
        # Check for common keywords
        column_words = set(re.split(r'[_\-\s]+', column_lower))
        
        similarity_scores = []
        
        for group_column in group:
            group_column_lower = group_column.lower()
            group_words = set(re.split(r'[_\-\s]+', group_column_lower))
            
            # Jaccard similarity
            intersection = len(column_words.intersection(group_words))
            union = len(column_words.union(group_words))
            
            if union > 0:
                similarity_scores.append(intersection / union)
        
        # Return average similarity
        return sum(similarity_scores) / len(similarity_scores) if similarity_scores else 0.0
