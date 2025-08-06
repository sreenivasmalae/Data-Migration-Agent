from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, Text, DateTime, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from typing import Dict, Any, Optional
import json
from datetime import datetime

# Optional import for Azure SQL Server
try:
    import pyodbc
    PYODBC_AVAILABLE = True
except ImportError:
    PYODBC_AVAILABLE = False
    pyodbc = None

from core.config import config
from core.logging_config import logger

Base = declarative_base()

class MigrationLog(Base):
    """Table to track migration history"""
    __tablename__ = 'migration_logs'
    
    id = Column(Integer, primary_key=True)
    source_file = Column(String(255), nullable=False)
    destination_table = Column(String(255), nullable=False)
    mappings = Column(Text)  # JSON string of mappings
    status = Column(String(50), nullable=False)
    records_processed = Column(Integer, default=0)
    records_failed = Column(Integer, default=0)
    error_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)

class DatabaseManager:
    """Database connection and utility manager"""
    
    def __init__(self, database_url: str = None):
        self.database_url = database_url or config.DATABASE_URL
        self.engine = create_engine(self.database_url)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.metadata = MetaData()
        
    def create_tables(self):
        """Create all tables"""
        try:
            Base.metadata.create_all(bind=self.engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Error creating tables: {e}")
            raise
    
    def get_session(self):
        """Get database session"""
        return self.SessionLocal()
    
    def get_table_schema(self, table_name: str) -> Dict[str, str]:
        """Get schema information for a table"""
        try:
            self.metadata.reflect(bind=self.engine)
            if table_name in self.metadata.tables:
                table = self.metadata.tables[table_name]
                schema = {}
                for column in table.columns:
                    schema[column.name] = str(column.type)
                return schema
            else:
                logger.warning(f"Table {table_name} not found")
                return {}
        except Exception as e:
            logger.error(f"Error getting table schema for {table_name}: {e}")
            return {}
    
    def get_all_tables(self) -> Dict[str, Dict[str, str]]:
        """Get schema information for all tables"""
        try:
            self.metadata.reflect(bind=self.engine)
            all_schemas = {}
            for table_name, table in self.metadata.tables.items():
                schema = {}
                for column in table.columns:
                    schema[column.name] = str(column.type)
                all_schemas[table_name] = schema
            return all_schemas
        except Exception as e:
            logger.error(f"Error getting all table schemas: {e}")
            return {}
    
    def log_migration(self, source_file: str, destination_table: str, 
                     mappings: Dict[str, Any], status: str, 
                     records_processed: int = 0, records_failed: int = 0,
                     error_message: str = None) -> int:
        """Log migration activity"""
        session = self.get_session()
        try:
            migration_log = MigrationLog(
                source_file=source_file,
                destination_table=destination_table,
                mappings=json.dumps(mappings),
                status=status,
                records_processed=records_processed,
                records_failed=records_failed,
                error_message=error_message
            )
            session.add(migration_log)
            session.commit()
            return migration_log.id
        except Exception as e:
            session.rollback()
            logger.error(f"Error logging migration: {e}")
            raise
        finally:
            session.close()
    
    def update_migration_status(self, migration_id: int, status: str, 
                              records_processed: int = None, records_failed: int = None,
                              error_message: str = None):
        """Update migration status"""
        session = self.get_session()
        try:
            migration_log = session.query(MigrationLog).filter(MigrationLog.id == migration_id).first()
            if migration_log:
                migration_log.status = status
                if records_processed is not None:
                    migration_log.records_processed = records_processed
                if records_failed is not None:
                    migration_log.records_failed = records_failed
                if error_message is not None:
                    migration_log.error_message = error_message
                if status in ['completed', 'failed']:
                    migration_log.completed_at = datetime.utcnow()
                session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Error updating migration status: {e}")
            raise
        finally:
            session.close()

class DestinationDatabaseManager:
    """Database manager for Azure SQL Server destination database"""
    
    def __init__(self):
        self.connection_string = config.dest_db_connection_string()
        self.engine = None
        self.SessionLocal = None
        self.metadata = MetaData()
        self._initialize_connection()
    
    def _initialize_connection(self):
        """Initialize connection to Azure SQL Server"""
        if not PYODBC_AVAILABLE:
            logger.warning("pyodbc not available - destination database connection disabled")
            return
            
        if not self.connection_string:
            logger.warning("No destination database configuration found")
            return
            
        # Try multiple connection strategies
        connection_strategies = [
            ("ODBC Driver 17", config.dest_db_connection_string()),
            ("FreeTDS", config.dest_db_connection_string_freetds())
        ]
        
        for driver_name, conn_string in connection_strategies:
            try:
                logger.info(f"Attempting connection with {driver_name} driver...")
                self.engine = create_engine(conn_string, echo=False)
                self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
                
                # Test the connection
                with self.engine.connect() as conn:
                    result = conn.execute(text("SELECT 1 as test"))
                    test_value = result.fetchone()[0]
                    if test_value == 1:
                        logger.info(f"Successfully connected to Azure SQL Server using {driver_name}")
                        return
                        
            except Exception as e:
                logger.warning(f"Failed to connect with {driver_name}: {e}")
                self.engine = None
                self.SessionLocal = None
                continue
        
        logger.error("Failed to connect with any available drivers")
        logger.info("Destination database will be disabled for this session")
    
    def is_connected(self) -> bool:
        """Check if connected to destination database"""
        return self.engine is not None and self.SessionLocal is not None
    
    def get_session(self):
        """Get database session for destination database"""
        if not self.is_connected():
            raise RuntimeError("Not connected to destination database")
        return self.SessionLocal()
    
    def get_table_schema(self, table_name: str) -> Dict[str, str]:
        """Get schema information for a table in destination database"""
        if not self.is_connected():
            logger.warning("Not connected to destination database")
            return {}
            
        try:
            self.metadata.reflect(bind=self.engine)
            if table_name in self.metadata.tables:
                table = self.metadata.tables[table_name]
                schema = {}
                for column in table.columns:
                    schema[column.name] = str(column.type)
                return schema
            else:
                logger.warning(f"Table {table_name} not found in destination database")
                return {}
        except Exception as e:
            logger.error(f"Error getting table schema for {table_name} in destination database: {e}")
            return {}
    
    def get_all_tables(self) -> Dict[str, Dict[str, str]]:
        """Get schema information for all tables in destination database"""
        if not self.is_connected():
            logger.warning("Not connected to destination database")
            return {}
            
        try:
            self.metadata.reflect(bind=self.engine)
            all_schemas = {}
            for table_name, table in self.metadata.tables.items():
                schema = {}
                for column in table.columns:
                    schema[column.name] = str(column.type)
                all_schemas[table_name] = schema
            return all_schemas
        except Exception as e:
            logger.error(f"Error getting all table schemas from destination database: {e}")
            return {}
    
    def create_table_from_mapping(self, table_name: str, mappings: Dict[str, Any]) -> bool:
        """Create a table in destination database based on mappings"""
        if not self.is_connected():
            logger.error("Not connected to destination database")
            return False
            
        try:
            # This is a placeholder - actual implementation would depend on mapping structure
            logger.info(f"Creating table {table_name} in destination database")
            # Implementation would create table based on mappings
            return True
        except Exception as e:
            logger.error(f"Error creating table {table_name} in destination database: {e}")
            return False
    
    def insert_data(self, table_name: str, data: list, mappings: Dict[str, Any]) -> tuple:
        """Insert data into destination database table"""
        if not self.is_connected():
            logger.error("Not connected to destination database")
            return 0, len(data)
            
        try:
            # This is a placeholder - actual implementation would insert data based on mappings
            logger.info(f"Inserting {len(data)} records into {table_name}")
            # Implementation would insert data based on mappings
            return len(data), 0  # success_count, error_count
        except Exception as e:
            logger.error(f"Error inserting data into {table_name}: {e}")
            return 0, len(data)

# Create global database manager instances
db_manager = DatabaseManager()
dest_db_manager = DestinationDatabaseManager()
