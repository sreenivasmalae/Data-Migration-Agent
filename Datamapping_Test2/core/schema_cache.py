#!/usr/bin/env python3
"""
Schema Cache Management
Provides caching functionality for destination database schemas to improve performance
"""

import json
import os
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

class SchemaCache:
    """Cache destination schemas to improve performance"""
    
    def __init__(self, cache_dir: str = None):
        if cache_dir is None:
            from core.config import config
            cache_dir = getattr(config, 'CACHE_DIR', 'cache')
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
    
    def _get_cache_key(self, connection_string: str) -> str:
        """Generate a cache key from connection string"""
        # Hash the connection string (excluding password for security)
        conn_parts = connection_string.split('@')
        if len(conn_parts) > 1:
            # Remove password from connection string for hashing
            safe_conn = f"connection@{conn_parts[1]}"
        else:
            safe_conn = connection_string
        
        return hashlib.md5(safe_conn.encode()).hexdigest()
    
    def _get_cache_file_path(self, cache_key: str) -> str:
        """Get the full path to cache file"""
        return os.path.join(self.cache_dir, f"schema_{cache_key}.json")
    
    def get_cached_schema(self, connection_string: str, max_age_hours: int = None) -> Optional[Dict[str, Any]]:
        """Get cached schema if it exists and is not expired"""
        try:
            if max_age_hours is None:
                from core.config import config
                max_age_hours = getattr(config, 'SCHEMA_CACHE_HOURS', 24)
                
            cache_key = self._get_cache_key(connection_string)
            cache_file = self._get_cache_file_path(cache_key)
            
            if not os.path.exists(cache_file):
                logger.info("No cached schema found")
                return None
            
            # Check if cache is expired
            file_mtime = datetime.fromtimestamp(os.path.getmtime(cache_file))
            if datetime.now() - file_mtime > timedelta(hours=max_age_hours):
                logger.info(f"Cached schema is expired (older than {max_age_hours} hours)")
                os.remove(cache_file)
                return None
            
            # Load cached schema
            with open(cache_file, 'r') as f:
                cached_data = json.load(f)
            
            logger.info(f"Loaded cached schema with {len(cached_data.get('destination_schema', {}))} tables")
            return cached_data
            
        except Exception as e:
            logger.error(f"Error loading cached schema: {str(e)}")
            return None
    
    def cache_schema(self, connection_string: str, schema_data: Dict[str, Any]) -> bool:
        """Cache the schema data"""
        try:
            cache_key = self._get_cache_key(connection_string)
            cache_file = self._get_cache_file_path(cache_key)
            
            # Add metadata
            cache_data = {
                **schema_data,
                "cached_at": datetime.now().isoformat(),
                "table_count": len(schema_data.get('destination_schema', {}))
            }
            
            with open(cache_file, 'w') as f:
                json.dump(cache_data, f, indent=2, default=str)
            
            logger.info(f"Cached schema with {cache_data['table_count']} tables")
            return True
            
        except Exception as e:
            logger.error(f"Error caching schema: {str(e)}")
            return False
    
    def clear_cache(self) -> bool:
        """Clear all cached schemas"""
        try:
            for file in os.listdir(self.cache_dir):
                if file.startswith("schema_") and file.endswith(".json"):
                    os.remove(os.path.join(self.cache_dir, file))
            logger.info("Schema cache cleared")
            return True
        except Exception as e:
            logger.error(f"Error clearing cache: {str(e)}")
            return False
    
    def get_cache_info(self) -> Dict[str, Any]:
        """Get information about cached schemas"""
        try:
            cache_files = [f for f in os.listdir(self.cache_dir) if f.startswith("schema_") and f.endswith(".json")]
            cache_info = {
                "cache_count": len(cache_files),
                "cached_schemas": []
            }
            
            for cache_file in cache_files:
                file_path = os.path.join(self.cache_dir, cache_file)
                file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                try:
                    with open(file_path, 'r') as f:
                        data = json.load(f)
                    
                    cache_info["cached_schemas"].append({
                        "file": cache_file,
                        "cached_at": data.get("cached_at", "Unknown"),
                        "table_count": data.get("table_count", 0),
                        "file_modified": file_mtime.isoformat(),
                        "age_hours": (datetime.now() - file_mtime).total_seconds() / 3600
                    })
                except:
                    continue
            
            return cache_info
            
        except Exception as e:
            logger.error(f"Error getting cache info: {str(e)}")
            return {"cache_count": 0, "cached_schemas": []}

# Global cache instance
schema_cache = SchemaCache()
