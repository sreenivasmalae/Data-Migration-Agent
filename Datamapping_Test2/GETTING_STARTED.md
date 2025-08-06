# 🚀 Data Migration Pipeline - Getting Started

Your modular Python-based agentic application for schema mapping and data migration is now fully installed and ready to use!

## ✅ What's Been Set Up

### 🏗️ Complete Application Structure
- **6 Modular Agents**: Schema ingestion, AI-powered mapping, human review, validation, migration, and reporting
- **Core Infrastructure**: Configuration management, logging, and database utilities
- **Pipeline Orchestration**: Complete end-to-end pipeline runner
- **API Service**: FastAPI-based REST service for backend integration
- **Test Suite**: Comprehensive testing framework

### 📦 Installed Dependencies
- **Python 3.9.6** with virtual environment
- **Azure OpenAI integration** (OpenAI 1.50.2)
- **Data processing** (Pandas 2.1.4, NumPy 1.24.4)
- **Web framework** (FastAPI 0.104.1, Streamlit 1.29.0)
- **Database** (SQLAlchemy 2.0.23)
- **Machine learning** (scikit-learn 1.3.2)
- **Visualization** (matplotlib 3.7.2, seaborn 0.12.2)
- **Testing** (pytest 7.4.3)

## 🏃‍♂️ Quick Start Guide

### 1. Configure Azure OpenAI
```bash
# Copy the template and add your credentials
cp .env.template .env

# Edit .env with your Azure OpenAI details:
# - AZURE_OPENAI_API_KEY
# - AZURE_OPENAI_ENDPOINT  
# - AZURE_OPENAI_DEPLOYMENT_NAME
```

### 2. Test the Setup
```bash
# Activate virtual environment
source venv/bin/activate

# Run quick validation
python quick_test.py

# Run comprehensive tests
python test_pipeline.py
```

### 3. Run Your First Migration

#### Option A: Standalone Pipeline
```bash
# For complete end-to-end migration
python pipeline_runner.py --source data/sample.xlsx --destination config/dest_schema.json

# For dry-run testing (recommended first)
python pipeline_runner.py --source data/sample.xlsx --destination config/dest_schema.json --dry-run
```

#### Option B: API Service
```bash
# Start the API service
python api_service.py

# Access web interface at http://localhost:8000
# Use REST endpoints for programmatic access
```

#### Option C: Interactive Human Review
```bash
# Start the Streamlit interface for human-in-the-loop review
streamlit run agents/human_review_agent.py
```

## 📁 Application Architecture

### Agents Overview
- **🔍 Schema Ingestion Agent**: Reads Excel/CSV files and destination schemas
- **🤖 Mapping Agent**: AI-powered mapping generation using Azure OpenAI with deterministic prompts
- **👥 Human Review Agent**: Human-in-the-loop validation with Streamlit interface
- **✅ Validation Agent**: Comprehensive data quality and mapping validation
- **🔄 Data Migration Agent**: Executes actual data migration with batch processing
- **📊 Reporting Agent**: Generates detailed migration reports with visualizations

### Key Features
- **Deterministic AI Processing**: Consistent mapping generation using structured prompts
- **Human-in-the-Loop**: Web-based review interface for mapping validation
- **Batch Processing**: Handles large datasets efficiently
- **Error Recovery**: Retry logic and comprehensive error handling
- **Audit Trail**: Complete logging and migration tracking
- **Multi-format Support**: Excel, CSV, JSON, and database destinations

## 🎯 Usage Examples

### Process an Excel File
```python
from pipeline_runner import DataMigrationPipeline

# Initialize pipeline
pipeline = DataMigrationPipeline({
    'source_file': 'data/customers.xlsx',
    'destination_schema': 'schemas/crm_schema.json',
    'batch_size': 1000
})

# Run complete pipeline
results = await pipeline.run_complete_pipeline()
```

### Generate AI Mappings
```python
from agents.mapping_agent import MappingAgent

# Initialize with Azure OpenAI config
agent = MappingAgent(config)

# Generate mappings
mappings = await agent.generate_mapping(
    source_schema={'name': 'string', 'email': 'string'},
    destination_schema={'customer_name': 'string', 'email_address': 'string'}
)
```

### Human Review Process
```python
from agents.human_review_agent import HumanReviewAgent

# Queue for human review
agent = HumanReviewAgent(config)
review_id = await agent.queue_for_review(mappings)

# Start review interface
agent.start_review_interface()  # Opens Streamlit app
```

## 🔧 Configuration Options

### Environment Variables (.env)
- **Azure OpenAI**: API key, endpoint, and deployment configuration
- **Processing**: Batch size, retry limits, confidence thresholds
- **Database**: Connection strings for advanced features
- **API**: Host, port, and security settings

### Advanced Features
- **Custom Transformations**: Add business-specific transformation logic
- **Multiple Destinations**: Database, file, and API destinations
- **Scheduling**: Recurring migration jobs
- **Monitoring**: Performance metrics and alerting

## 📊 Monitoring and Reports

### Generated Reports Include
- **Executive Summary**: High-level migration statistics
- **Data Quality Assessment**: Validation results and quality scores
- **Performance Analytics**: Processing speed and resource utilization
- **Error Analysis**: Detailed error categorization and frequency
- **Recommendations**: Actionable insights for improvements

### Export Formats
- **HTML**: Interactive web reports with charts
- **Excel**: Structured data for analysis
- **JSON**: Machine-readable format for integration

## 🆘 Troubleshooting

### Common Issues
1. **Import Errors**: Ensure virtual environment is activated (`source venv/bin/activate`)
2. **Azure OpenAI Errors**: Verify credentials in `.env` file
3. **Memory Issues**: Reduce batch size in configuration
4. **Permission Errors**: Check file/directory permissions

### Getting Help
- Review logs in `logs/` directory
- Run `python quick_test.py` for system validation
- Check error messages in pipeline output
- Verify Azure OpenAI quota and permissions

## 🚀 What's Next

### Immediate Actions
1. ✅ **Configure Azure OpenAI** - Add your credentials to `.env`
2. ✅ **Test with sample data** - Run `python test_pipeline.py`
3. ✅ **Try the web interface** - Start API service or Streamlit app
4. ✅ **Process your first dataset** - Run end-to-end pipeline

### Advanced Usage
- **Customize transformations** for your specific business rules
- **Integrate with existing systems** using the REST API
- **Set up scheduled migrations** for recurring data flows
- **Add custom validation rules** for domain-specific requirements
- **Extend with additional agents** for specialized processing

Your data migration pipeline is now ready for production use! 🎉
