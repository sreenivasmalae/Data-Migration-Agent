# Data Migration Pipeline

A modular Python-based agentic application for intelligent schema mapping and data migration using Azure OpenAI and human-in-the-loop interaction.

## 🚀 Features

- **Modular Agent Architecture**: Each component is an independent agent with well-defined inputs/outputs
- **AI-Powered Mapping**: Uses Azure OpenAI GPT-4 for intelligent schema mapping suggestions
- **Human-in-the-Loop**: Interactive review process for low-confidence mappings
- **Multi-format Support**: Excel/CSV source, JSON schema or database destination
- **Deterministic Processing**: Chunked processing to avoid hallucinations
- **1-to-Many Mappings**: Supports complex source-to-destination relationships
- **Comprehensive Logging**: Full audit trail and error tracking
- **Dry-Run Support**: Validate mappings without actual data migration

## 🏗️ Architecture

The system consists of 6 main agents:

### 1. SchemaIngestionAgent
- Reads Excel files with multiple sheets
- Extracts column names and data types using pandas
- Supports JSON schema files or database metadata via SQLAlchemy

### 2. CandidateMatcherAgent
- Suggests relevant destination tables for each source table
- Uses heuristics and semantic similarity (TF-IDF, cosine similarity)
- Domain-specific pattern matching

### 3. ColumnGrouperAgent
- Groups columns by semantic meaning (identity, contact, education, etc.)
- Handles 1-to-many table splits
- Smart grouping based on column names and types

### 4. MappingAgent
- Azure OpenAI-powered mapping generation
- Deterministic prompts with confidence scoring
- Supports column transformations and foreign key preservation

### 5. HumanReviewAgent
- Streamlit-based review interface
- Command-line review option
- Configurable confidence thresholds

### 6. MigrationExecutorAgent
- Executes actual data migration
- Batch processing for large datasets
- Comprehensive error handling and rollback

## 📦 Installation

1. **Clone the repository**:
```bash
git clone <repository-url>
cd Datamapping_Test2
```

2. **Install dependencies**:
```bash
pip install -r requirements.txt
```

3. **Set up environment variables**:
```bash
cp .env.example .env
# Edit .env with your Azure OpenAI credentials
```

Required environment variables:
- `AZURE_OPENAI_API_KEY`: Your Azure OpenAI API key
- `AZURE_OPENAI_ENDPOINT`: Your Azure OpenAI endpoint URL
- `AZURE_OPENAI_DEPLOYMENT_NAME`: Your GPT-4 deployment name
- `DATABASE_URL`: Database connection string (optional, defaults to SQLite)

## 🎯 Quick Start

### 1. Initialize the Database
```bash
python pipeline_runner.py --init-db --excel sample.xlsx --dest-schema schema.json
```

### 2. Run Complete Pipeline
```bash
python pipeline_runner.py \
  --excel /path/to/source.xlsx \
  --dest-schema /path/to/destination_schema.json
```

### 3. Skip Human Review (Auto-approve high-confidence mappings)
```bash
python pipeline_runner.py \
  --excel source.xlsx \
  --dest-schema schema.json \
  --skip-review
```

### 4. Dry Run (Validate without migrating)
```bash
python pipeline_runner.py \
  --excel source.xlsx \
  --dest-schema schema.json \
  --dry-run
```

## 📁 Project Structure

```
Datamapping_Test2/
├── agents/                          # Agent modules
│   ├── __init__.py
│   ├── schema_ingestion_agent.py    # Excel/schema reading
│   ├── candidate_matcher_agent.py   # Table matching
│   ├── column_grouper_agent.py      # Column grouping
│   ├── mapping_agent.py             # AI-powered mapping
│   ├── human_review_agent.py        # Human review interface
│   └── migration_executor_agent.py  # Data migration execution
├── core/                            # Core utilities
│   ├── __init__.py
│   ├── config.py                    # Configuration management
│   ├── logging_config.py            # Logging setup
│   └── database.py                  # Database utilities
├── pipeline_runner.py               # Main orchestration script
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment variables template
└── README.md                        # This file
```

## 🔧 Usage Examples

### Example 1: Simple Excel to Database Migration

1. **Prepare your files**:
   - `employees.xlsx` with sheets: `personal_details`, `employment_history`
   - `destination_schema.json` with target database schema

2. **Run the pipeline**:
```bash
python pipeline_runner.py \
  --excel employees.xlsx \
  --dest-schema destination_schema.json
```

3. **Review mappings** (if prompted):
   - Use Streamlit interface: `streamlit run review_interface.py`
   - Or use command-line prompts

### Example 2: Database-to-Database Migration

```bash
python pipeline_runner.py \
  --excel source_data.xlsx \
  --dest-schema "postgresql://user:pass@localhost/target_db"
```

### Example 3: Batch Processing with Custom Confidence

Set `CONFIDENCE_THRESHOLD=0.8` in `.env` for stricter auto-approval:

```bash
python pipeline_runner.py \
  --excel large_dataset.xlsx \
  --dest-schema schema.json \
  --skip-review  # Only 0.8+ confidence mappings will be processed
```

## 📊 Output Files

The pipeline generates several output files in the `mappings/` directory:

- `schemas_<pipeline_id>.json`: Source and destination schemas
- `candidates_<pipeline_id>.json`: Candidate table matches
- `column_groups_<pipeline_id>.json`: Column groupings
- `ai_mappings_<pipeline_id>.json`: AI-generated mappings
- `approved_mappings_<pipeline_id>.json`: Human-approved mappings
- `migration_results_<pipeline_id>.json`: Migration execution results
- `pipeline_results_<pipeline_id>.json`: Complete pipeline summary

## 🎨 Human Review Interface

### Streamlit Interface (Recommended)
```bash
streamlit run review_interface.py
```

Features:
- Interactive mapping review
- Edit mappings inline
- Approve/reject with rationale
- Real-time statistics

### Command-Line Interface
For server environments or automated workflows:
- Prompted review for each mapping
- Simple y/n/skip options
- Suitable for CI/CD integration

## 🔍 Monitoring and Logging

- **Logs**: Stored in `logs/` directory with timestamp
- **Database**: Migration history tracked in `migration_logs` table
- **Audit Trail**: Complete pipeline execution history
- **Error Tracking**: Detailed error messages and stack traces

## ⚡ Performance Optimization

### For Large Datasets:
1. **Adjust batch size**: Set `BATCH_SIZE=5000` in `.env`
2. **Use database destination**: Direct DB connection vs JSON schema
3. **Parallel processing**: The pipeline uses async operations
4. **Memory management**: Chunked Excel reading for large files

### For High Accuracy:
1. **Lower confidence threshold**: `CONFIDENCE_THRESHOLD=0.6`
2. **Manual review**: Don't skip human review for critical migrations
3. **Custom prompts**: Modify `MappingAgent` prompts for domain-specific needs

## 🚦 Error Handling

The pipeline includes comprehensive error handling:

- **Validation**: File existence, schema compatibility
- **Graceful degradation**: Continue processing other mappings if one fails
- **Rollback support**: Database transactions for data integrity
- **Resume capability**: Can restart from failed stages

## 🧪 Testing

Run individual agents for testing:

```python
# Test schema ingestion
from agents.schema_ingestion_agent import SchemaIngestionAgent
agent = SchemaIngestionAgent()
schema = await agent.ingest_excel_schema("test.xlsx")
```

## 🤝 Contributing

1. **Follow the modular design**: Each agent should be independently testable
2. **Maintain async compatibility**: Use `async def` for new methods
3. **Add comprehensive logging**: Use the configured logger
4. **Update documentation**: Keep README and docstrings current

## 📝 API Reference

### SchemaIngestionAgent
```python
async def ingest_excel_schema(excel_path: str) -> Dict[str, Dict[str, str]]
async def ingest_destination_schema(schema_source: Union[str, Dict]) -> Dict[str, Dict[str, str]]
```

### MappingAgent
```python
async def generate_mapping(source_table: str, column_group: List[str], 
                          candidate_dest_tables: Dict[str, Dict[str, str]]) -> Dict[str, Any]
```

### MigrationExecutorAgent
```python
async def execute_migration(excel_file_path: str, approved_mappings: List[Dict[str, Any]], 
                           dry_run: bool = False) -> Dict[str, Any]
```

## 🔒 Security Considerations

- **API Keys**: Store Azure OpenAI keys securely in environment variables
- **Database Access**: Use connection pooling and proper authentication
- **Data Privacy**: Logs may contain sensitive data - configure retention policies
- **Input Validation**: All file paths and inputs are validated

## 🐛 Troubleshooting

### Common Issues:

1. **Azure OpenAI Connection Failed**:
   - Check API key and endpoint URL
   - Verify deployment name matches your Azure setup

2. **Excel Reading Errors**:
   - Ensure file is not password-protected
   - Check for merged cells or complex formatting

3. **Memory Issues with Large Files**:
   - Increase batch size
   - Use database destination instead of JSON

4. **Low Mapping Confidence**:
   - Review column naming conventions
   - Add domain-specific patterns to `ColumnGrouperAgent`

### Debug Mode:
Set `LOG_LEVEL=DEBUG` in `.env` for verbose logging.

## 📈 Roadmap

- [ ] Support for additional source formats (JSON, CSV, API)
- [ ] Advanced transformation functions
- [ ] Machine learning model for mapping prediction
- [ ] REST API interface
- [ ] Docker containerization
- [ ] Integration with popular ETL tools

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Azure OpenAI for intelligent mapping capabilities
- Streamlit for the interactive review interface
- SQLAlchemy for database abstraction
- Pandas for data processing
