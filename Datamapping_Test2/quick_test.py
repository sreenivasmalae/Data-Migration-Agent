#!/usr/bin/env python3
"""Quick test script to verify the application setup"""

import os
import sys
from pathlib import Path

def test_application_structure():
    """Test that all required files and directories exist"""
    print("🔍 Testing application structure...")
    
    required_files = [
        'agents/schema_ingestion_agent.py',
        'agents/mapping_agent.py',
        'agents/human_review_agent.py',
        'agents/validation_agent.py',
        'agents/data_migration_agent.py',
        'agents/reporting_agent.py',
        'core/config.py',
        'core/logging_config.py',
        'core/database.py',
        'pipeline_runner.py',
        'api_service.py',
        'requirements.txt',
        'test_pipeline.py'
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
        else:
            print(f"✅ {file_path}")
    
    if missing_files:
        print(f"\n❌ Missing files: {missing_files}")
        return False
    
    print("\n✅ All required files found!")
    return True

def test_imports():
    """Test that all modules can be imported"""
    print("\n🔍 Testing module imports...")
    
    try:
        from agents.schema_ingestion_agent import SchemaIngestionAgent
        print("✅ SchemaIngestionAgent")
        
        from agents.mapping_agent import MappingAgent
        print("✅ MappingAgent")
        
        from agents.human_review_agent import HumanReviewAgent
        print("✅ HumanReviewAgent")
        
        from agents.validation_agent import ValidationAgent
        print("✅ ValidationAgent")
        
        from agents.data_migration_agent import DataMigrationAgent
        print("✅ DataMigrationAgent")
        
        from agents.reporting_agent import ReportingAgent
        print("✅ ReportingAgent")
        
        from core.config import Config
        print("✅ Config")
        
        from core.logging_config import setup_logging
        print("✅ Logging")
        
        from core.database import DatabaseManager
        print("✅ DatabaseManager")
        
        print("\n✅ All modules imported successfully!")
        return True
        
    except ImportError as e:
        print(f"\n❌ Import error: {e}")
        return False

def check_environment():
    """Check Python version and virtual environment"""
    print("\n🔍 Checking environment...")
    
    print(f"Python version: {sys.version}")
    print(f"Virtual environment: {sys.prefix}")
    print(f"Working directory: {os.getcwd()}")
    
    # Check if we're in a virtual environment
    in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
    if in_venv:
        print("✅ Running in virtual environment")
    else:
        print("⚠️  Not running in virtual environment")
    
    return in_venv

def main():
    """Run all tests"""
    print("🚀 Data Migration Pipeline - Quick Test\n")
    
    structure_ok = test_application_structure()
    imports_ok = test_imports()
    env_ok = check_environment()
    
    print("\n" + "="*50)
    print("SUMMARY:")
    print("="*50)
    
    if structure_ok and imports_ok and env_ok:
        print("🎉 All tests passed! Your application is ready to use.")
        print("\nNext steps:")
        print("1. Create a .env file with your Azure OpenAI credentials")
        print("2. Run 'python test_pipeline.py' for a full test")
        print("3. Run 'python pipeline_runner.py' for the main application")
        print("4. Run 'python api_service.py' for the API service")
    else:
        print("❌ Some tests failed. Please check the errors above.")

if __name__ == "__main__":
    main()
