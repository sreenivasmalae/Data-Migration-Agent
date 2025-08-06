#!/usr/bin/env python3
"""
Data Migration Pipeline Web UI
Interactive web interface for uploading Excel files, viewing schemas, and managing mappings
"""

import streamlit as st
import pandas as pd
import json
import os
import asyncio
import time
from typing import Dict, Any, List
from datetime import datetime

# Import pipeline components
from pipeline_runner import DataMigrationPipeline
from agents.schema_ingestion_agent import SchemaIngestionAgent
from core.database import dest_db_manager
from core.config import codef main():
    st.markdown("<div class='main-header'>🚀 Data Migration Pipeline</div>", unsafe_allow_html=True)
    
    # Sidebar for navigation
    with st.sidebar:
        st.header("Navigation")
        page = st.selectbox("Choose a page:", [
            "📤 File Upload & Schema",
            "🔍 Schema Review",
            "🔗 Generate Mappings", 
            "📊 View Results",
            "⚙️ Settings"
        ])
        
        # Debug information in sidebar
        st.write("---")
        st.write("**Debug Info:**")
        st.write(f"Source schema loaded: {'source_schema' in st.session_state}")
        st.write(f"Dest schema loaded: {'destination_schema' in st.session_state}")
        st.write(f"File processed: {st.session_state.get('uploaded_file_processed', False)}")
        
        if 'source_schema' in st.session_state:
            st.write(f"Source tables: {len(st.session_state.source_schema)}")
        if 'destination_schema' in st.session_state:
            st.write(f"Dest tables: {len(st.session_state.destination_schema)}")
    
    # Show loading spinner for page navigation
    with st.spinner(f"Loading {page}..."):
        time.sleep(0.1)  # Brief pause to show spinnere.logging_config import logger
from core.schema_cache import schema_cache

# Page configuration
st.set_page_config(
    page_title="Data Migration Pipeline",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

async def run_pipeline_async(excel_file_path, table_descriptions=None):
    """Run the pipeline asynchronously"""
    try:
        pipeline = DataMigrationPipeline()
        
        # Run complete pipeline with table descriptions
        results = await pipeline.run_complete_pipeline(
            excel_file_path=excel_file_path,
            skip_human_review=True,  # Skip human review for web UI
            dry_run=False,
            table_descriptions=table_descriptions
        )
        
        return results
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        return {"status": "failed", "error": str(e)}

# Custom CSS for better UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .section-header {
        font-size: 1.5rem;
        color: #ff7f0e;
        margin-top: 2rem;
        margin-bottom: 1rem;
    }
    .success-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
        margin: 1rem 0;
    }
    .warning-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        color: #856404;
        margin: 1rem 0;
    }
    .error-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        color: #721c24;
        margin: 1rem 0;
    }
    .mapping-card {
        border: 1px solid #dee2e6;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 0.5rem 0;
        background-color: #f8f9fa;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'uploaded_file_processed' not in st.session_state:
    st.session_state.uploaded_file_processed = False
if 'source_schema' not in st.session_state:
    st.session_state.source_schema = {}
if 'destination_schema' not in st.session_state:
    st.session_state.destination_schema = {}
if 'mappings' not in st.session_state:
    st.session_state.mappings = []
if 'pipeline_results' not in st.session_state:
    st.session_state.pipeline_results = {}

class SchemaCache:
    """Handle caching of destination schemas"""
    
    CACHE_FILE = "cache/destination_schema_cache.json"
    
    @classmethod
    def ensure_cache_dir(cls):
        """Ensure cache directory exists"""
        os.makedirs("cache", exist_ok=True)
    
    @classmethod
    def save_schema(cls, schema: Dict[str, Any], schema_name: str = "default"):
        """Save schema to cache"""
        cls.ensure_cache_dir()
        cache_data = {
            "schema_name": schema_name,
            "schema": schema,
            "cached_at": datetime.now().isoformat(),
            "connection_info": {
                "host": config.DEST_DB_HOST,
                "database": config.DEST_DB_NAME
            }
        }
        
        try:
            with open(cls.CACHE_FILE, 'w') as f:
                json.dump(cache_data, f, indent=2)
            return True
        except Exception as e:
            logger.error(f"Error saving schema cache: {e}")
            return False
    
    @classmethod
    def load_schema(cls) -> Dict[str, Any]:
        """Load schema from cache"""
        try:
            if os.path.exists(cls.CACHE_FILE):
                with open(cls.CACHE_FILE, 'r') as f:
                    cache_data = json.load(f)
                    
                # Validate cache is for current connection
                current_connection = {
                    "host": config.DEST_DB_HOST,
                    "database": config.DEST_DB_NAME
                }
                
                if cache_data.get("connection_info") == current_connection:
                    return cache_data.get("schema", {})
                else:
                    logger.info("Cache invalidated due to connection change")
            
            return {}
        except Exception as e:
            logger.error(f"Error loading schema cache: {e}")
            return {}
    
    @classmethod
    def is_cache_valid(cls, max_age_hours: int = 24) -> bool:
        """Check if cache is valid and recent"""
        try:
            if os.path.exists(cls.CACHE_FILE):
                with open(cls.CACHE_FILE, 'r') as f:
                    cache_data = json.load(f)
                    
                cached_at = datetime.fromisoformat(cache_data.get("cached_at", ""))
                age_hours = (datetime.now() - cached_at).total_seconds() / 3600
                
                return age_hours < max_age_hours
            return False
        except Exception:
            return False

def load_destination_schema():
    """Load destination schema with caching"""
    # First try to load from cache
    cached_schema = SchemaCache.load_schema()
    
    if cached_schema and SchemaCache.is_cache_valid():
        st.session_state.destination_schema = cached_schema
        return cached_schema
    
    # If no valid cache, try to get from database
    if dest_db_manager.is_connected():
        try:
            with st.spinner("Loading destination schema from database..."):
                schema = dest_db_manager.get_all_tables()
                if schema:
                    st.session_state.destination_schema = schema
                    # Cache the schema
                    SchemaCache.save_schema(schema)
                    return schema
        except Exception as e:
            st.error(f"Error loading schema from database: {e}")
    
    # Fallback to sample schema
    try:
        if os.path.exists("sample_destination_schema.json"):
            with open("sample_destination_schema.json", 'r') as f:
                schema = json.load(f)
                st.session_state.destination_schema = schema
                return schema
    except Exception as e:
        st.error(f"Error loading sample schema: {e}")
    
    return {}

def process_uploaded_file(uploaded_file):
    """Process uploaded Excel file and extract schema"""
    try:
        # Save uploaded file temporarily
        temp_file_path = f"temp_{uploaded_file.name}"
        with open(temp_file_path, "wb") as f:
            f.write(uploaded_file.getvalue())
        
        # Use enhanced schema ingestion
        from enhanced_schema_agent import EnhancedSchemaIngestionAgent
        schema_agent = EnhancedSchemaIngestionAgent()
        
        # Extract source schema (basic version for compatibility)
        excel_file = pd.ExcelFile(temp_file_path)
        source_schema = {}
        
        for sheet_name in excel_file.sheet_names:
            df = pd.read_excel(temp_file_path, sheet_name=sheet_name, nrows=5)
            columns = list(df.columns)
            source_schema[sheet_name] = columns
        
        # Clean up temp file
        os.remove(temp_file_path)
        
        if source_schema:
            st.session_state.source_schema = source_schema
            st.session_state.uploaded_file_processed = True
            # Store the original file data for later use
            st.session_state.uploaded_file_data = uploaded_file.getvalue()
            st.session_state.uploaded_file_name = uploaded_file.name
            return True
        return False
        
    except Exception as e:
        st.error(f"Error processing file: {e}")
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        return False

def display_schema_info(schema: Dict[str, Any], title: str):
    """Display schema information in a nice format"""
    st.markdown(f"<div class='section-header'>{title}</div>", unsafe_allow_html=True)
    
    if not schema:
        st.warning("No schema data available")
        return
    
    for table_name, columns in schema.items():
        with st.expander(f"📊 Table: {table_name} ({len(columns)} columns)"):
            if isinstance(columns, dict):
                # Display as DataFrame for better visualization
                df = pd.DataFrame([
                    {"Column": col, "Type": data_type} 
                    for col, data_type in columns.items()
                ])
                st.dataframe(df, use_container_width=True)
            elif isinstance(columns, list):
                # Display as list
                for i, col in enumerate(columns, 1):
                    st.write(f"{i}. {col}")

def display_mappings(mappings: List[Dict[str, Any]]):
    """Display generated mappings in a user-friendly format"""
    st.markdown("<div class='section-header'>🔗 Generated Mappings</div>", unsafe_allow_html=True)
    
    if not mappings:
        st.warning("No mappings generated yet")
        return
    
    for i, mapping in enumerate(mappings, 1):
        confidence = mapping.get('confidence', 0)
        confidence_color = "green" if confidence >= 0.8 else "orange" if confidence >= 0.6 else "red"
        
        with st.expander(f"Mapping {i}: {mapping.get('source_columns', [])} → {mapping.get('destination_table', 'Unknown')} (Confidence: {confidence:.2f})"):
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("Source")
                st.write(f"**Table:** {mapping.get('source_table', 'Unknown')}")
                st.write(f"**Columns:** {', '.join(mapping.get('source_columns', []))}")
            
            with col2:
                st.subheader("Destination")
                st.write(f"**Table:** {mapping.get('destination_table', 'Unknown')}")
                dest_cols = mapping.get('destination_columns', [])
                if dest_cols:
                    st.write(f"**Columns:** {', '.join(dest_cols)}")
                
            # Column mapping details
            column_mapping = mapping.get('column_mapping', {})
            if column_mapping:
                st.subheader("Column Mappings")
                mapping_df = pd.DataFrame([
                    {"Source Column": src, "Destination Column": dst}
                    for src, dst in column_mapping.items()
                ])
                st.dataframe(mapping_df, use_container_width=True)
            
            # Confidence and rationale
            st.markdown(f"**Confidence:** <span style='color: {confidence_color}'>{confidence:.2f}</span>", unsafe_allow_html=True)
            
            rationale = mapping.get('rationale', 'No rationale provided')
            st.write(f"**Rationale:** {rationale}")
            
            # Transform information
            transform = mapping.get('transform')
            if transform:
                st.write(f"**Transform:** {transform}")

# Enhanced schema display functions
def display_destination_schema_loading():
    """Display destination schema loading with progress and table information"""
    st.subheader("🎯 Destination Database Schema")
    
    if 'destination_schema_detailed' not in st.session_state:
        with st.spinner("Loading destination schema from Azure SQL Server..."):
            # Create progress indicators
            progress_bar = st.progress(0)
            status_text = st.empty()
            table_list = st.empty()
            
            try:
                agent = SchemaIngestionAgent()
                
                # Update progress
                progress_bar.progress(20)
                status_text.text("🔌 Connecting to Azure SQL Server...")
                
                # Load schema with metadata and caching
                schema_result = asyncio.run(agent.get_destination_schema_cached())
                
                progress_bar.progress(60)
                status_text.text("📋 Extracting table metadata and descriptions...")
                
                if schema_result and 'destination_schema' in schema_result:
                    st.session_state.destination_schema_detailed = schema_result['destination_schema']
                    
                    # Show discovered tables
                    progress_bar.progress(80)
                    status_text.text("📊 Processing table descriptions...")
                    
                    # Display table discovery results
                    table_names = list(st.session_state.destination_schema_detailed.keys())
                    if len(table_names) <= 5:
                        table_display = ', '.join(table_names)
                    else:
                        table_display = f"{', '.join(table_names[:5])} and {len(table_names)-5} more"
                    
                    table_list.success(f"✅ Discovered {len(table_names)} tables: {table_display}")
                    
                    progress_bar.progress(100)
                    status_text.text("✅ Schema loaded successfully!")
                    
                    # Clear progress indicators after 2 seconds
                    time.sleep(1)
                    progress_bar.empty()
                    status_text.empty()
                    
                else:
                    st.error("❌ Failed to load destination schema")
                    return
                    
            except Exception as e:
                st.error(f"❌ Error loading destination schema: {str(e)}")
                logger.error(f"Schema loading error: {e}")
                return
    
    # Display schema information
    if 'destination_schema_detailed' in st.session_state:
        schema = st.session_state.destination_schema_detailed
        
        # Schema summary
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("📋 Total Tables", len(schema))
        with col2:
            total_columns = sum(table.get('column_count', 0) for table in schema.values())
            st.metric("📊 Total Columns", total_columns)
        with col3:
            tables_with_desc = sum(1 for table in schema.values() 
                                 if table.get('description') and table.get('description') != 'No description available')
            st.metric("📝 Tables with Descriptions", tables_with_desc)
        
        st.success(f"✅ **{len(schema)} tables loaded from Azure SQL Server**")
        
        # Cache information
        cache_info = schema_cache.get_cache_info()
        if cache_info.get('cache_count', 0) > 0:
            with st.expander("💾 Cache Information"):
                st.info(f"Using cached schema data. {cache_info['cache_count']} schemas in cache.")
                if st.button("🔄 Refresh Schema (Clear Cache)"):
                    schema_cache.clear_cache()
                    if 'destination_schema_detailed' in st.session_state:
                        del st.session_state.destination_schema_detailed
                    st.rerun()
        
        # Create expandable sections for each table
        for table_name, table_info in schema.items():
            with st.expander(f"📋 **{table_name}** ({table_info.get('column_count', 0)} columns)"):
                
                # Table description
                description = table_info.get('description', 'No description available')
                if description and description != 'No description available':
                    st.info(f"**📝 Description:** {description}")
                else:
                    st.warning("⚠️ No table description available")
                
                # Table details
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Schema", table_info.get('schema', 'dbo'))
                with col2:
                    st.metric("Columns", table_info.get('column_count', 0))
                with col3:
                    st.metric("Table Name", table_info.get('table_name', table_name))
                
                # Column details
                st.subheader("📊 Columns")
                columns_data = []
                
                for col_name, col_info in table_info.get('columns', {}).items():
                    description_text = col_info.get('description', 'No description')
                    if len(description_text) > 50:
                        description_text = description_text[:50] + '...'
                    
                    columns_data.append({
                        'Column': col_name,
                        'SQL Type': col_info.get('sql_type', 'Unknown'),
                        'Python Type': col_info.get('type', 'Unknown'),
                        'Nullable': '✅' if col_info.get('nullable', False) else '❌',
                        'Description': description_text
                    })
                
                if columns_data:
                    df = pd.DataFrame(columns_data)
                    st.dataframe(df, use_container_width=True)
                else:
                    st.info("No column information available")

def enhanced_schema_display():
    """Enhanced schema display with real-time loading feedback"""
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📤 Source Schema (Excel)")
        if 'source_schema' in st.session_state:
            schema = st.session_state.source_schema
            
            # Source schema summary
            st.metric("📋 Source Tables", len(schema))
            
            for table_name, table_info in schema.items():
                # Handle both list format (column names) and dict format (column details)
                if isinstance(table_info, list):
                    column_count = len(table_info)
                    columns_data = [{'Column': col, 'Type': 'string'} for col in table_info]
                else:
                    column_count = len(table_info)
                    columns_data = [{'Column': col, 'Type': dtype} for col, dtype in table_info.items()]
                
                with st.expander(f"📊 **{table_name}** ({column_count} columns)"):
                    # Show table description if available
                    if hasattr(st.session_state, 'table_descriptions') and table_name in st.session_state.table_descriptions:
                        st.info(f"**📝 Description:** {st.session_state.table_descriptions[table_name]}")
                    
                    # Column information
                    columns_df = pd.DataFrame(columns_data)
                    st.dataframe(columns_df, use_container_width=True)
        else:
            st.info("📁 Upload an Excel file to see source schema")
    
    with col2:
        st.subheader("📥 Destination Schema")
        
        # Check for either detailed or basic destination schema
        if 'destination_schema_detailed' in st.session_state:
            display_destination_schema_loading()
        elif 'destination_schema' in st.session_state:
            # Display basic destination schema
            schema = st.session_state.destination_schema
            st.success(f"✅ **{len(schema)} tables loaded from destination database**")
            
            for table_name, table_info in schema.items():
                if isinstance(table_info, dict):
                    column_count = len(table_info)
                    with st.expander(f"📋 **{table_name}** ({column_count} columns)"):
                        columns_df = pd.DataFrame([
                            {'Column': col, 'Type': dtype} 
                            for col, dtype in table_info.items()
                        ])
                        st.dataframe(columns_df, use_container_width=True)
                else:
                    st.info(f"� **{table_name}** - Schema format not recognized")
            
            # Offer to load detailed schema
            if st.button("🔄 Load Detailed Schema with Descriptions"):
                display_destination_schema_loading()
        else:
            st.info("🔄 Loading destination schema...")
            try:
                display_destination_schema_loading()
            except Exception as e:
                st.error(f"❌ Error loading destination schema: {e}")
                st.info("Please try loading destination schema from the File Upload page")

# Main UI
def main():
    st.markdown("<div class='main-header'>🚀 Data Migration Pipeline</div>", unsafe_allow_html=True)
    
    # Sidebar for navigation
    with st.sidebar:
        st.header("Navigation")
        page = st.selectbox("Choose a page:", [
            "📤 File Upload & Schema",
            "� Schema Review",
            "�🔗 Generate Mappings", 
            "📊 View Results",
            "⚙️ Settings"
        ])
    
    # Page 1: File Upload & Schema
    if page == "📤 File Upload & Schema":
        st.header("Upload Excel File")
        
        # File upload
        uploaded_file = st.file_uploader(
            "Choose an Excel file",
            type=['xlsx', 'xls'],
            help="Upload your Excel file. Each sheet will be treated as a source table."
        )
        
        if uploaded_file is not None:
            st.success(f"File uploaded: {uploaded_file.name}")
            
            if st.button("Process File", type="primary"):
                with st.spinner("Processing Excel file..."):
                    if process_uploaded_file(uploaded_file):
                        st.success("✅ File processed successfully!")
                        st.balloons()
                    else:
                        st.error("❌ Failed to process file")
        
        # Display source schema if processed
        if st.session_state.uploaded_file_processed and st.session_state.source_schema:
            display_schema_info(st.session_state.source_schema, "📋 Source Schema (Excel Sheets)")
            
            # Table descriptions
            st.markdown("<div class='section-header'>📝 Table Descriptions</div>", unsafe_allow_html=True)
            st.info("Provide descriptions for each table to improve mapping accuracy")
            
            table_descriptions = {}
            for table_name in st.session_state.source_schema.keys():
                description = st.text_area(
                    f"Description for '{table_name}':",
                    key=f"desc_{table_name}",
                    placeholder=f"Describe what the '{table_name}' table contains...",
                    height=100
                )
                if description:
                    table_descriptions[table_name] = description
            
            # Store descriptions in session state
            st.session_state.table_descriptions = table_descriptions
        
        # Load and display destination schema
        st.markdown("<div class='section-header'>🎯 Destination Schema</div>", unsafe_allow_html=True)
        
        col1, col2 = st.columns([3, 1])
        with col1:
            if st.button("Load Destination Schema", type="secondary"):
                with st.spinner("Loading destination schema..."):
                    load_destination_schema()
        
        with col2:
            if st.button("Clear Cache"):
                if os.path.exists(SchemaCache.CACHE_FILE):
                    os.remove(SchemaCache.CACHE_FILE)
                    st.success("Cache cleared!")
        
        # Show cache status
        if SchemaCache.is_cache_valid():
            st.markdown("<div class='success-box'>✅ Using cached destination schema</div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='warning-box'>⚠️ No valid cache found, will load from database</div>", unsafe_allow_html=True)
        
        # Display destination schema
        if st.session_state.destination_schema:
            display_schema_info(st.session_state.destination_schema, "🗄️ Destination Schema")
    
    # Page 2: Schema Review
    elif page == "🔍 Schema Review":
        st.header("🔍 Schema Review")
        st.markdown("Review and compare source and destination schemas with detailed metadata")
        
        # Debug information
        st.sidebar.write("**Debug Info:**")
        st.sidebar.write(f"Source schema in session: {'source_schema' in st.session_state}")
        st.sidebar.write(f"Dest schema in session: {'destination_schema' in st.session_state}")
        st.sidebar.write(f"Dest detailed schema in session: {'destination_schema_detailed' in st.session_state}")
        
        # Check if we have source schema
        if 'source_schema' not in st.session_state:
            st.warning("⚠️ Please upload an Excel file first to see source schema!")
            st.info("👈 Go to 'File Upload & Schema' page to upload your Excel file")
            return
        
        # Auto-load destination schema if not already loaded
        if ('destination_schema_detailed' not in st.session_state and 
            'destination_schema' not in st.session_state):
            st.info("🔄 Loading destination schema automatically...")
            with st.spinner("Loading destination schema..."):
                try:
                    load_destination_schema()
                    st.success("✅ Destination schema loaded!")
                except Exception as e:
                    st.error(f"❌ Error loading destination schema: {e}")
                    st.info("Please try loading it manually from the File Upload page")
        
        try:
            enhanced_schema_display()
        except Exception as e:
            st.error(f"❌ Error in schema display: {e}")
            st.info("Please try refreshing the page or uploading your file again")
        
        # Schema comparison section - handle both schema storage formats
        dest_schema = None
        if 'destination_schema_detailed' in st.session_state:
            dest_schema = st.session_state.destination_schema_detailed
        elif 'destination_schema' in st.session_state:
            dest_schema = st.session_state.destination_schema
        
        if 'source_schema' in st.session_state and dest_schema:
            st.subheader("⚖️ Schema Comparison")
            
            source_count = len(st.session_state.source_schema)
            dest_count = len(dest_schema)
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("📤 Source Tables", source_count)
            with col2:
                st.metric("📥 Destination Tables", dest_count)
            with col3:
                if source_count > 0 and dest_count > 0:
                    compatibility = min(source_count / dest_count, dest_count / source_count) * 100
                    st.metric("🎯 Schema Compatibility", f"{compatibility:.1f}%")
            
            # Show table matching opportunities
            st.subheader("🔗 Potential Table Matches")
            source_tables = list(st.session_state.source_schema.keys())
            dest_tables = list(dest_schema.keys())
            
            matches_found = 0
            for source_table in source_tables:
                for dest_table in dest_tables:
                    # Simple name matching
                    if (source_table.lower() in dest_table.lower() or 
                        dest_table.lower() in source_table.lower() or
                        source_table.lower().replace('_', '') == dest_table.lower().replace('_', '')):
                        
                        # Get destination table description for context
                        if isinstance(dest_schema[dest_table], dict):
                            dest_info = dest_schema[dest_table]
                            dest_desc = dest_info.get('description', 'No description')
                        else:
                            dest_desc = 'No description'
                        
                        st.success(f"🎯 **{source_table}** → **{dest_table}**")
                        if dest_desc and dest_desc != 'No description available':
                            st.caption(f"📝 {dest_desc}")
                        matches_found += 1
                        break
            
            if matches_found == 0:
                st.info("🔍 No obvious table name matches found. AI mapping will help identify relationships.")
        
        elif 'source_schema' in st.session_state:
            st.warning("⚠️ Destination schema not loaded. Loading now...")
            if st.button("🔄 Load Destination Schema"):
                try:
                    load_destination_schema()
                    st.success("✅ Schema loaded! Please refresh the page.")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Error loading schema: {e}")
        else:
            st.error("❌ No schemas available for comparison")
    
    # Page 3: Generate Mappings
    # Page 3: Generate Mappings
    elif page == "🔗 Generate Mappings":
        st.header("Generate Column Mappings")
        
        if not st.session_state.uploaded_file_processed:
            st.warning("⚠️ Please upload and process an Excel file first!")
            return
        
        if not st.session_state.destination_schema:
            st.warning("⚠️ Please load the destination schema first!")
            if st.button("Load Destination Schema Now"):
                with st.spinner("Loading destination schema..."):
                    load_destination_schema()
                st.rerun()
            return
        
        st.success("✅ Ready to generate mappings!")
        
        # Configuration options
        col1, col2 = st.columns(2)
        with col1:
            confidence_threshold = st.slider(
                "Confidence Threshold", 
                min_value=0.0, 
                max_value=1.0, 
                value=0.8, 
                step=0.1,
                help="Minimum confidence score for auto-approval"
            )
        
        with col2:
            dry_run = st.checkbox("Dry Run Mode", value=True, help="Preview mappings without actual data migration")
        
        if st.button("🚀 Generate Mappings", type="primary"):
            if not hasattr(st.session_state, 'uploaded_file_data'):
                st.error("Please upload your file again for mapping generation")
                return
            
            # Save uploaded file temporarily for pipeline
            temp_file_path = "temp_pipeline_file.xlsx"
            
            try:
                with open(temp_file_path, "wb") as f:
                    f.write(st.session_state.uploaded_file_data)
                
                with st.spinner("Generating mappings... This may take a few minutes."):
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    # Simulate progress updates
                    for i in range(20, 101, 20):
                        time.sleep(1)
                        progress_bar.progress(i)
                        if i == 20:
                            status_text.text("Analyzing source schema...")
                        elif i == 40:
                            status_text.text("Matching candidate tables...")
                        elif i == 60:
                            status_text.text("Grouping columns...")
                        elif i == 80:
                            status_text.text("Generating AI mappings...")
                        elif i == 100:
                            status_text.text("Finalizing results...")
                    
                    # Run the actual pipeline
                    table_descriptions = getattr(st.session_state, 'table_descriptions', {})
                    results = asyncio.run(run_pipeline_async(temp_file_path, table_descriptions))
                    
                    if results and results.get('status') == 'completed':
                        st.success("✅ Mappings generated successfully!")
                        
                        # Extract mappings from results
                        mapping_stage = results.get('stages', {}).get('mapping_generation', {})
                        mappings = mapping_stage.get('mappings', [])
                        
                        st.session_state.mappings = mappings
                        st.session_state.pipeline_results = results
                        
                        st.balloons()
                    else:
                        st.error("❌ Failed to generate mappings")
            
            except Exception as e:
                st.error(f"Error during pipeline execution: {e}")
            
            finally:
                # Clean up temp file
                if os.path.exists(temp_file_path):
                    os.remove(temp_file_path)
        
        # Display existing mappings
        if st.session_state.mappings:
            display_mappings(st.session_state.mappings)
    
    # Page 3: View Results
    # Page 4: View Results
    elif page == "📊 View Results":
        st.header("Pipeline Results")
        
        if not st.session_state.pipeline_results:
            st.warning("⚠️ No pipeline results available. Please generate mappings first!")
            return
        
        results = st.session_state.pipeline_results
        
        # Overall status
        status = results.get('status', 'unknown')
        if status == 'completed':
            st.success(f"✅ Pipeline Status: {status.upper()}")
        else:
            st.error(f"❌ Pipeline Status: {status.upper()}")
        
        # Pipeline details
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Pipeline ID", results.get('pipeline_id', 'N/A'))
        
        with col2:
            stages = results.get('stages', {})
            completed_stages = len([s for s in stages.values() if s.get('status') == 'completed'])
            st.metric("Completed Stages", f"{completed_stages}/{len(stages)}")
        
        with col3:
            mappings = st.session_state.mappings
            high_confidence = len([m for m in mappings if m.get('confidence', 0) >= 0.8])
            st.metric("High Confidence Mappings", f"{high_confidence}/{len(mappings)}")
        
        # Stage details
        st.subheader("Stage Details")
        for stage_name, stage_info in stages.items():
            status_emoji = "✅" if stage_info.get('status') == 'completed' else "❌"
            st.write(f"{status_emoji} **{stage_name.replace('_', ' ').title()}**: {stage_info.get('status', 'unknown')}")
        
        # Mappings summary
        if st.session_state.mappings:
            st.subheader("Mappings Summary")
            display_mappings(st.session_state.mappings)
        
        # Export options
        st.subheader("Export Results")
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("📄 Export Mappings as JSON"):
                mappings_json = json.dumps(st.session_state.mappings, indent=2)
                st.download_button(
                    label="Download Mappings JSON",
                    data=mappings_json,
                    file_name=f"mappings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )
        
        with col2:
            if st.button("📊 Export Results as CSV"):
                # Convert mappings to CSV format
                csv_data = []
                for mapping in st.session_state.mappings:
                    csv_data.append({
                        'Source Table': mapping.get('source_table', ''),
                        'Source Columns': ', '.join(mapping.get('source_columns', [])),
                        'Destination Table': mapping.get('destination_table', ''),
                        'Destination Columns': ', '.join(mapping.get('destination_columns', [])),
                        'Confidence': mapping.get('confidence', 0),
                        'Rationale': mapping.get('rationale', '')
                    })
                
                df = pd.DataFrame(csv_data)
                csv = df.to_csv(index=False)
                
                st.download_button(
                    label="Download Results CSV",
                    data=csv,
                    file_name=f"pipeline_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
    
    # Page 4: Settings
    # Page 5: Settings
    elif page == "⚙️ Settings":
        st.header("Configuration Settings")
        
        # Database connection status
        st.subheader("Database Connections")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Logging Database (SQLite)**")
            try:
                from core.database import db_manager
                st.success("✅ Connected")
            except Exception as e:
                st.error(f"❌ Error: {e}")
        
        with col2:
            st.write("**Destination Database (Azure SQL)**")
            if dest_db_manager.is_connected():
                st.success("✅ Connected")
                st.write(f"Host: {config.DEST_DB_HOST}")
                st.write(f"Database: {config.DEST_DB_NAME}")
            else:
                st.error("❌ Not connected")
        
        # Azure OpenAI configuration
        st.subheader("Azure OpenAI Configuration")
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Endpoint:**", config.AZURE_OPENAI_ENDPOINT or "Not configured")
            st.write("**Deployment:**", config.AZURE_OPENAI_DEPLOYMENT_NAME or "Not configured")
        
        with col2:
            api_key_configured = bool(config.AZURE_OPENAI_API_KEY)
            if api_key_configured:
                st.success("✅ API Key configured")
            else:
                st.warning("⚠️ API Key not configured")
        
        # Cache management
        st.subheader("Cache Management")
        
        cache_valid = SchemaCache.is_cache_valid()
        if cache_valid:
            st.success("✅ Schema cache is valid and up-to-date")
        else:
            st.warning("⚠️ No valid schema cache found")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ Clear Schema Cache"):
                if os.path.exists(SchemaCache.CACHE_FILE):
                    os.remove(SchemaCache.CACHE_FILE)
                    st.success("Cache cleared successfully!")
                    st.rerun()
                else:
                    st.info("No cache to clear")
        
        with col2:
            if st.button("🔄 Refresh Destination Schema"):
                with st.spinner("Refreshing schema..."):
                    load_destination_schema()
                    st.success("Schema refreshed!")
                    st.rerun()

if __name__ == "__main__":
    main()
