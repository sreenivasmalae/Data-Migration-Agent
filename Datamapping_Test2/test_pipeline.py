#!/usr/bin/env python3
"""
Test Script for Data Migration Pipeline

This script demonstrates how to use individual agents and test the pipeline.
"""

import asyncio
import pandas as pd
from pathlib import Path

from agents.schema_ingestion_agent import SchemaIngestionAgent
from agents.candidate_matcher_agent import CandidateMatcherAgent
from agents.column_grouper_agent import ColumnGrouperAgent
from core.logging_config import logger

async def test_individual_agents():
    """Test individual agents with sample data"""
    
    print("🧪 Testing Individual Agents")
    print("=" * 50)
    
    # Create sample Excel file for testing
    sample_data = {
        'personal_details': pd.DataFrame({
            'user_id': [1, 2, 3],
            'first_name': ['John', 'Jane', 'Bob'],
            'last_name': ['Doe', 'Smith', 'Johnson'],
            'email': ['john@email.com', 'jane@email.com', 'bob@email.com'],
            'phone': ['123-456-7890', '987-654-3210', '555-123-4567'],
            'date_of_birth': ['1990-01-01', '1985-05-15', '1992-12-03']
        }),
        'education_info': pd.DataFrame({
            'user_id': [1, 2, 3],
            'degree': ['Bachelor', 'Master', 'PhD'],
            'university': ['MIT', 'Stanford', 'Harvard'],
            'major': ['Computer Science', 'Data Science', 'Physics'],
            'graduation_year': [2015, 2018, 2020]
        })
    }
    
    # Save sample Excel file
    sample_excel_path = "sample_data.xlsx"
    with pd.ExcelWriter(sample_excel_path, engine='openpyxl') as writer:
        for sheet_name, df in sample_data.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
    
    print(f"✅ Created sample Excel file: {sample_excel_path}")
    
    try:
        # Test 1: Schema Ingestion Agent
        print("\n1️⃣ Testing Schema Ingestion Agent")
        schema_agent = SchemaIngestionAgent()
        
        # Test Excel schema ingestion
        source_schema = await schema_agent.ingest_excel_schema(sample_excel_path)
        print(f"   Source schema extracted: {len(source_schema)} tables")
        for table, columns in source_schema.items():
            print(f"   - {table}: {list(columns.keys())}")
        
        # Test destination schema ingestion
        dest_schema = await schema_agent.ingest_destination_schema("sample_destination_schema.json")
        print(f"   Destination schema loaded: {len(dest_schema)} tables")
        
        # Test 2: Candidate Matcher Agent
        print("\n2️⃣ Testing Candidate Matcher Agent")
        matcher_agent = CandidateMatcherAgent()
        
        candidates = await matcher_agent.find_candidate_tables(source_schema, dest_schema)
        print(f"   Candidate matches found:")
        for source_table, candidate_tables in candidates.items():
            print(f"   - {source_table} → {candidate_tables}")
        
        # Test 3: Column Grouper Agent
        print("\n3️⃣ Testing Column Grouper Agent")
        grouper_agent = ColumnGrouperAgent()
        
        for table_name, table_schema in source_schema.items():
            groups = await grouper_agent.group_columns(table_name, table_schema)
            print(f"   {table_name} groups: {groups}")
        
        print("\n✅ All agent tests completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        logger.error(f"Test failed: {e}")
        raise
    
    finally:
        # Cleanup
        if Path(sample_excel_path).exists():
            Path(sample_excel_path).unlink()
            print(f"🧹 Cleaned up sample file: {sample_excel_path}")

async def test_pipeline_dry_run():
    """Test the complete pipeline in dry-run mode"""
    
    print("\n🚀 Testing Complete Pipeline (Dry Run)")
    print("=" * 50)
    
    try:
        from pipeline_runner import DataMigrationPipeline
        
        # Create a more comprehensive sample Excel file
        sample_data = {
            'employee_data': pd.DataFrame({
                'emp_id': [1, 2, 3, 4, 5],
                'first_name': ['Alice', 'Bob', 'Carol', 'David', 'Eva'],
                'last_name': ['Johnson', 'Smith', 'Brown', 'Wilson', 'Davis'],
                'email_address': ['alice@company.com', 'bob@company.com', 'carol@company.com', 'david@company.com', 'eva@company.com'],
                'phone_number': ['555-0101', '555-0102', '555-0103', '555-0104', '555-0105'],
                'birth_date': ['1990-01-15', '1985-06-20', '1992-03-10', '1988-11-05', '1995-08-22'],
                'company_email': ['alice.j@corp.com', 'bob.s@corp.com', 'carol.b@corp.com', 'david.w@corp.com', 'eva.d@corp.com']
            }),
            'education_records': pd.DataFrame({
                'employee_id': [1, 2, 3, 4, 5],
                'degree_type': ['Bachelor', 'Master', 'Bachelor', 'PhD', 'Master'],
                'field_of_study': ['Computer Science', 'Business', 'Engineering', 'Physics', 'Data Science'],
                'institution': ['MIT', 'Harvard', 'Stanford', 'Caltech', 'CMU'],
                'graduation_year': [2012, 2010, 2014, 2015, 2018],
                'gpa_score': [3.8, 3.9, 3.7, 4.0, 3.85]
            })
        }
        
        # Save sample Excel file
        test_excel_path = "test_employee_data.xlsx"
        with pd.ExcelWriter(test_excel_path, engine='openpyxl') as writer:
            for sheet_name, df in sample_data.items():
                df.to_excel(writer, sheet_name=sheet_name, index=False)
        
        print(f"✅ Created test Excel file: {test_excel_path}")
        
        # Run pipeline in dry-run mode
        pipeline = DataMigrationPipeline()
        results = await pipeline.run_complete_pipeline(
            excel_file_path=test_excel_path,
            destination_schema_source="sample_destination_schema.json",
            skip_human_review=True,  # Skip review for testing
            dry_run=True  # Don't actually insert data
        )
        
        print(f"\n📊 Pipeline Results:")
        print(f"   Pipeline ID: {results['pipeline_id']}")
        print(f"   Status: {results['status']}")
        print(f"   Stages completed: {len(results['stages'])}")
        
        for stage_name, stage_results in results['stages'].items():
            print(f"   - {stage_name}: {stage_results['status']}")
        
        print("\n✅ Pipeline dry-run completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Pipeline test failed: {e}")
        logger.error(f"Pipeline test failed: {e}")
        raise
    
    finally:
        # Cleanup
        if Path(test_excel_path).exists():
            Path(test_excel_path).unlink()
            print(f"🧹 Cleaned up test file: {test_excel_path}")

def test_configuration():
    """Test configuration and environment setup"""
    
    print("\n⚙️ Testing Configuration")
    print("=" * 50)
    
    from core.config import config
    
    print(f"   Azure OpenAI Endpoint: {config.AZURE_OPENAI_ENDPOINT}")
    print(f"   Azure OpenAI API Version: {config.AZURE_OPENAI_API_VERSION}")
    print(f"   Deployment Name: {config.AZURE_OPENAI_DEPLOYMENT_NAME}")
    print(f"   Database URL: {config.DATABASE_URL}")
    print(f"   Confidence Threshold: {config.CONFIDENCE_THRESHOLD}")
    print(f"   Batch Size: {config.BATCH_SIZE}")
    
    # Check if configuration is valid
    if config.validate():
        print("   ✅ Configuration is valid")
    else:
        print("   ⚠️ Configuration incomplete - Azure OpenAI credentials missing")
        print("   Please update your .env file with proper Azure OpenAI credentials")

async def main():
    """Main test function"""
    
    print("🧪 Data Migration Pipeline Test Suite")
    print("=" * 60)
    
    # Test configuration
    test_configuration()
    
    # Test individual agents
    await test_individual_agents()
    
    # Only run pipeline test if configuration is valid
    from core.config import config
    if config.validate():
        await test_pipeline_dry_run()
    else:
        print("\n⚠️ Skipping pipeline test due to missing Azure OpenAI configuration")
        print("   To run full tests, please configure your .env file with Azure OpenAI credentials")
    
    print("\n🎉 Test suite completed!")

if __name__ == "__main__":
    asyncio.run(main())
