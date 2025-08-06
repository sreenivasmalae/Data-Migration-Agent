#!/usr/bin/env python3
"""
Test script for schema caching functionality
"""

import asyncio
from core.schema_cache import schema_cache
from core.config import config
from agents.schema_ingestion_agent import SchemaIngestionAgent

async def test_schema_cache():
    """Test the schema caching functionality"""
    print("🧪 Testing Schema Cache Functionality")
    print("=" * 50)
    
    # Initialize schema agent
    schema_agent = SchemaIngestionAgent()
    
    # Test 1: Cache info
    print("\n1. Current cache status:")
    cache_info = schema_cache.get_cache_info()
    print(f"   📁 Cached schemas: {cache_info['cache_count']}")
    
    if cache_info['cache_count'] > 0:
        for cached in cache_info['cached_schemas']:
            print(f"   • {cached['table_count']} tables, {cached['age_hours']:.1f}h old")
    
    # Test 2: Try to get cached schema
    print("\n2. Testing cached schema retrieval:")
    connection_string = config.dest_db_connection_string()
    
    if connection_string:
        cached_schema = await schema_agent.get_destination_schema_cached(use_cache=True)
        if cached_schema:
            table_count = len(cached_schema.get('destination_schema', {}))
            cached_at = cached_schema.get('cached_at', 'Unknown')
            print(f"   ✅ Loaded {table_count} tables from cache")
            print(f"   📅 Cached at: {cached_at}")
        else:
            print("   ⚠️ No cached schema available, would fetch from database")
    else:
        print("   ❌ No database connection string configured")
    
    # Test 3: Cache configuration
    print("\n3. Cache configuration:")
    print(f"   ⏰ Cache expiration: {config.SCHEMA_CACHE_HOURS} hours")
    print(f"   📂 Cache directory: {schema_cache.cache_dir}")
    
    # Test 4: Cache management
    print("\n4. Cache management options:")
    print("   🔄 Force refresh: load_destination_schema(force_refresh=True)")
    print("   🗑️ Clear cache: schema_cache.clear_cache()")
    
    print("\n✅ Cache test completed!")

if __name__ == "__main__":
    asyncio.run(test_schema_cache())
