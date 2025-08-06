#!/usr/bin/env python3
"""
Data Migration Pipeline Runner
Simple script to run the complete data migration pipeline with your data files
"""

import asyncio
import sys
from pathlib import Path

from pipeline_runner import PipelineRunner
from core.logging_config import logger

async def run_migration(source_file: str, destination_schema: str, dry_run: bool = True):
    """
    Run the complete data migration pipeline
    
    Args:
        source_file: Path to the Excel source file
        destination_schema: Path to the destination schema JSON file
        dry_run: If True, no actual data will be migrated (default: True)
    """
    
    # Validate input files
    if not Path(source_file).exists():
        print(f"❌ Source file not found: {source_file}")
        return
        
    if not Path(destination_schema).exists():
        print(f"❌ Destination schema file not found: {destination_schema}")
        return
    
    print("🚀 Starting Data Migration Pipeline")
    print("=" * 50)
    print(f"📁 Source file: {source_file}")
    print(f"📋 Destination schema: {destination_schema}")
    print(f"🧪 Dry run mode: {dry_run}")
    print()
    
    try:
        # Initialize pipeline
        pipeline = PipelineRunner()
        
        # Run the complete pipeline
        results = await pipeline.run_complete_pipeline(
            excel_file_path=source_file,
            destination_schema_path=destination_schema,
            dry_run=dry_run
        )
        
        # Display results
        print("\n📊 Pipeline Results:")
        print("=" * 30)
        print(f"Pipeline ID: {results.get('pipeline_id', 'N/A')}")
        print(f"Status: {results.get('status', 'N/A')}")
        print(f"Stages completed: {len(results.get('stages', {}))}")
        
        for stage_name, stage_info in results.get('stages', {}).items():
            status = stage_info.get('status', 'unknown')
            emoji = "✅" if status == "completed" else "❌" if status == "failed" else "⏳"
            print(f"  {emoji} {stage_name}: {status}")
        
        if results.get('status') == 'completed':
            print(f"\n🎉 Pipeline completed successfully!")
            
            # Show mapping summary
            mappings = results.get('stages', {}).get('mapping_generation', {}).get('mappings', [])
            if mappings:
                print(f"\n📋 Generated {len(mappings)} mappings:")
                for i, mapping in enumerate(mappings, 1):
                    confidence = mapping.get('confidence', 0)
                    source_cols = mapping.get('source_columns', [])
                    dest_table = mapping.get('destination_table', 'unknown')
                    print(f"  {i}. {source_cols} → {dest_table} (confidence: {confidence:.2f})")
            
            # Show migration summary
            migration_info = results.get('stages', {}).get('data_migration', {})
            if migration_info:
                records = migration_info.get('records_processed', 0)
                print(f"\n📈 Migration summary: {records} records processed")
                
                if dry_run:
                    print("   Note: This was a dry run - no actual data was migrated")
                else:
                    print("   ✅ Data successfully migrated to destination database")
        else:
            print(f"\n❌ Pipeline failed with status: {results.get('status')}")
            error = results.get('error')
            if error:
                print(f"Error: {error}")
                
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        print(f"\n❌ Pipeline execution failed: {e}")
        sys.exit(1)

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run data migration pipeline")
    parser.add_argument("source_file", help="Path to Excel source file")
    parser.add_argument("--destination-schema", "-d", 
                       default="sample_destination_schema.json",
                       help="Path to destination schema JSON file (default: sample_destination_schema.json)")
    parser.add_argument("--production", action="store_true",
                       help="Run in production mode (actually migrate data, not dry run)")
    
    args = parser.parse_args()
    
    # Run the migration
    dry_run = not args.production
    asyncio.run(run_migration(args.source_file, args.destination_schema, dry_run))

if __name__ == "__main__":
    main()
