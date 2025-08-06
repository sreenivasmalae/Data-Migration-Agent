#!/bin/bash

# Data Migration Pipeline Quick Start
# This script demonstrates how to use your data migration pipeline

echo "🚀 Data Migration Pipeline - Quick Start Guide"
echo "=============================================="
echo

# Show current configuration
echo "📋 Current Configuration:"
echo "  Azure OpenAI Endpoint: ${AZURE_OPENAI_ENDPOINT:-Not set}"
echo "  Azure SQL Server Host: ${DEST_DB_HOST:-Not set}"
echo "  Database Name: ${DEST_DB_NAME:-Not set}"
echo

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

echo "📝 Available commands:"
echo "1. Test the pipeline with sample data (dry run):"
echo "   python3 run_migration.py sample_data.xlsx"
echo
echo "2. Run with your own Excel file (dry run):"
echo "   python3 run_migration.py your_data.xlsx --destination-schema your_schema.json"
echo
echo "3. Run in production mode (actually migrate data):"
echo "   python3 run_migration.py your_data.xlsx --production"
echo
echo "4. Run the test suite:"
echo "   python3 test_pipeline.py"
echo

echo "💡 Tips:"
echo "  - Always test with --dry-run first (default behavior)"
echo "  - Use --production only when you're ready to migrate actual data"
echo "  - Check logs/ directory for detailed execution logs"
echo "  - Check mappings/ directory for generated schemas and mappings"
echo

echo "📊 Pipeline Status:"
if python3 -c "from core.database import db_manager; print('✅ Database connected')" 2>/dev/null; then
    echo "  ✅ Logging database ready"
else
    echo "  ❌ Database connection issue"
fi

if python3 -c "from core.database import dest_db_manager; print('Connected:', dest_db_manager.is_connected())" 2>/dev/null; then
    echo "  ✅ Destination database configured"
else
    echo "  ⚠️  Destination database not connected (ODBC drivers needed for production)"
fi

if python3 -c "from core.config import config; print('✅ Configuration loaded')" 2>/dev/null; then
    echo "  ✅ Configuration loaded"
else
    echo "  ❌ Configuration issue"
fi

echo
echo "🎯 To run a quick test:"
echo "python3 test_pipeline.py"
