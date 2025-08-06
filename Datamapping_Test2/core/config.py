import os
from dotenv import load_dotenv
from typing import Optional

load_dotenv()

class Config:
    """Configuration management for the application"""
    
    # Azure OpenAI Configuration
    AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
    AZURE_OPENAI_DEPLOYMENT_NAME: str = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4")
    
    # Database Configuration
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./data_migration.db")
    
    # Destination Database Configuration (Azure SQL Server)
    DEST_DB_HOST: str = os.getenv("DEST_DB_HOST", "")
    DEST_DB_USER: str = os.getenv("DEST_DB_USER", "")
    DEST_DB_PASSWORD: str = os.getenv("DEST_DB_PASSWORD", "")
    DEST_DB_NAME: str = os.getenv("DEST_DB_NAME", "")
    DEST_DB_PORT: int = int(os.getenv("DEST_DB_PORT", "1433"))
    DEST_DB_ENCRYPT: bool = os.getenv("DEST_DB_ENCRYPT", "yes").lower() == "yes"
    DEST_DB_TRUST_CERT: bool = os.getenv("DEST_DB_TRUST_CERT", "yes").lower() == "yes"
    
    # Application Settings
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.7"))
    BATCH_SIZE: int = int(os.getenv("BATCH_SIZE", "1000"))
    
    # Cache Settings
    SCHEMA_CACHE_HOURS: int = int(os.getenv("SCHEMA_CACHE_HOURS", "24"))  # Cache schemas for 24 hours by default
    
    # Directories
    LOGS_DIR: str = "logs"
    MAPPINGS_DIR: str = "mappings"
    DATA_DIR: str = "data"
    CACHE_DIR: str = "cache"
    
    @classmethod
    def dest_db_connection_string(cls) -> str:
        """Generate Azure SQL Server connection string for destination database"""
        if not all([cls.DEST_DB_HOST, cls.DEST_DB_USER, cls.DEST_DB_PASSWORD, cls.DEST_DB_NAME]):
            return ""
        
        # MSSQL with pyodbc driver - try ODBC Driver 17 first, fallback to FreeTDS
        return (
            f"mssql+pyodbc://{cls.DEST_DB_USER}:{cls.DEST_DB_PASSWORD}@"
            f"{cls.DEST_DB_HOST}:{cls.DEST_DB_PORT}/{cls.DEST_DB_NAME}?"
            f"driver=ODBC+Driver+17+for+SQL+Server&"
            f"TrustServerCertificate={'yes' if cls.DEST_DB_TRUST_CERT else 'no'}&"
            f"Encrypt={'yes' if cls.DEST_DB_ENCRYPT else 'no'}"
        )
    
    @classmethod
    def dest_db_connection_string_freetds(cls) -> str:
        """Generate Azure SQL Server connection string using FreeTDS driver"""
        if not all([cls.DEST_DB_HOST, cls.DEST_DB_USER, cls.DEST_DB_PASSWORD, cls.DEST_DB_NAME]):
            return ""
        
        # MSSQL with FreeTDS driver (fallback)
        return (
            f"mssql+pyodbc://{cls.DEST_DB_USER}:{cls.DEST_DB_PASSWORD}@"
            f"{cls.DEST_DB_HOST}:{cls.DEST_DB_PORT}/{cls.DEST_DB_NAME}?"
            f"driver=FreeTDS&"
            f"TDS_Version=8.0"
        )
    
    @classmethod
    def validate(cls) -> bool:
        """Validate required configuration"""
        required_fields = [
            cls.AZURE_OPENAI_API_KEY,
            cls.AZURE_OPENAI_ENDPOINT
        ]
        return all(field for field in required_fields)
    
    @classmethod
    def get_openai_config(cls) -> dict:
        """Get OpenAI configuration for Azure"""
        return {
            "api_key": cls.AZURE_OPENAI_API_KEY,
            "azure_endpoint": cls.AZURE_OPENAI_ENDPOINT,
            "api_version": cls.AZURE_OPENAI_API_VERSION
        }

# Create global config instance
config = Config()
