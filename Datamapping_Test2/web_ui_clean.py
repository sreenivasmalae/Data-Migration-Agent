#!/usr/bin/env python3
"""
Data Migration Pipeline Web UI - Clean Version
Fixed version with proper loading indicators and error handling
"""

import streamlit as st
import pandas as pd
import json
import os
import asyncio
import time
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import networkx as nx
from typing import Dict, Any, List
from datetime import datetime
from collections import defaultdict

# Import pipeline components
from pipeline_runner import DataMigrationPipeline
from agents.schema_ingestion_agent import SchemaIngestionAgent
from core.database import dest_db_manager
from core.config import config
from core.schema_cache import schema_cache
from core.logging_config import logger
from core.schema_cache import schema_cache

# Page configuration
st.set_page_config(
    page_title="Data Migration Pipeline",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'uploaded_file_processed' not in st.session_state:
    st.session_state.uploaded_file_processed = False
if 'source_schema' not in st.session_state:
    st.session_state.source_schema = {}
if 'destination_schema' not in st.session_state:
    st.session_state.destination_schema = {}
    # Try to load cached destination schema automatically
    connection_string = config.dest_db_connection_string()
    if connection_string:
        cached_schema = schema_cache.get_cached_schema(connection_string)
        if cached_schema and 'destination_schema' in cached_schema:
            st.session_state.destination_schema = cached_schema['destination_schema']
if 'source_table_descriptions' not in st.session_state:
    st.session_state.source_table_descriptions = {}
if 'mappings' not in st.session_state:
    st.session_state.mappings = []
if 'pipeline_results' not in st.session_state:
    st.session_state.pipeline_results = {}

async def run_pipeline_async(excel_file_path, table_descriptions=None, destination_schema=None):
    """Run the pipeline asynchronously"""
    try:
        pipeline = DataMigrationPipeline()
        
        # Run complete pipeline with table descriptions and destination schema
        results = await pipeline.run_complete_pipeline(
            excel_file_path=excel_file_path,
            destination_schema_path=destination_schema,  # Use None for cached schema
            skip_human_review=True,  # Skip human review for web UI
            dry_run=False,
            table_descriptions=table_descriptions
        )
        
        return results
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        return {"status": "failed", "error": str(e)}

def load_destination_schema(force_refresh: bool = False):
    """Load destination schema with caching and progress indicators"""
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    try:
        # Check cache first unless force refresh
        if not force_refresh:
            status_text.text("🔍 Checking cache...")
            progress_bar.progress(10)
            
            connection_string = config.dest_db_connection_string()
            if connection_string:
                cached_schema = schema_cache.get_cached_schema(connection_string)
                if cached_schema and 'destination_schema' in cached_schema:
                    status_text.text("⚡ Using cached schema...")
                    progress_bar.progress(100)
                    st.session_state.destination_schema = cached_schema['destination_schema']
                    
                    # Show cache info
                    cache_info = cached_schema.get('cached_at', 'Unknown')
                    table_count = cached_schema.get('table_count', 0)
                    st.success(f"✅ Loaded {table_count} tables from cache (cached at: {cache_info})")
                    
                    time.sleep(0.5)
                    progress_bar.empty()
                    status_text.empty()
                    return cached_schema['destination_schema']
        
        # Load fresh from database
        status_text.text("🔌 Connecting to database...")
        progress_bar.progress(25)
        
        if dest_db_manager.is_connected():
            status_text.text("📋 Loading table schemas...")
            progress_bar.progress(50)
            
            schema = dest_db_manager.get_all_tables()
            
            status_text.text("💾 Saving to cache...")
            progress_bar.progress(75)
            
            if schema:
                # Cache the schema
                schema_data = {
                    'destination_schema': schema,
                    'cached_at': datetime.now().isoformat(),
                    'table_count': len(schema)
                }
                
                connection_string = config.dest_db_connection_string()
                if connection_string:
                    schema_cache.cache_schema(connection_string, schema_data)
                
                st.session_state.destination_schema = schema
                status_text.text("✅ Schema loaded and cached successfully!")
                progress_bar.progress(100)
                
                st.success(f"✅ Loaded {len(schema)} tables and cached for future use")
                
                time.sleep(1)
                progress_bar.empty()
                status_text.empty()
                return schema
        
        status_text.text("❌ Failed to connect to database")
        progress_bar.empty()
        return {}
        
    except Exception as e:
        status_text.text(f"❌ Error: {str(e)}")
        progress_bar.empty()
        st.error(f"Error loading schema: {e}")
        return {}

def process_uploaded_file(uploaded_file):
    """Process uploaded Excel file with progress indicators"""
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    try:
        status_text.text("📁 Saving uploaded file...")
        progress_bar.progress(20)
        
        # Save uploaded file temporarily
        temp_file_path = f"temp_{uploaded_file.name}"
        with open(temp_file_path, "wb") as f:
            f.write(uploaded_file.getvalue())
        
        status_text.text("📊 Reading Excel sheets...")
        progress_bar.progress(40)
        
        # Extract source schema
        excel_file = pd.ExcelFile(temp_file_path)
        source_schema = {}
        
        status_text.text("🔍 Analyzing column types...")
        progress_bar.progress(60)
        
        for sheet_name in excel_file.sheet_names:
            df = pd.read_excel(temp_file_path, sheet_name=sheet_name, nrows=5)
            columns = list(df.columns)
            source_schema[sheet_name] = columns
        
        status_text.text("💾 Storing schema...")
        progress_bar.progress(80)
        
        # Clean up temp file
        os.remove(temp_file_path)
        
        if source_schema:
            st.session_state.source_schema = source_schema
            st.session_state.uploaded_file_processed = True
            st.session_state.uploaded_file_data = uploaded_file.getvalue()
            st.session_state.uploaded_file_name = uploaded_file.name
            
            status_text.text("✅ File processed successfully!")
            progress_bar.progress(100)
            time.sleep(1)
            progress_bar.empty()
            status_text.empty()
            return True
        
        status_text.text("❌ No data found in file")
        progress_bar.empty()
        return False
        
    except Exception as e:
        status_text.text(f"❌ Error: {str(e)}")
        progress_bar.empty()
        st.error(f"Error processing file: {e}")
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        return False

def create_mapping_network_diagram(mappings: List[Dict[str, Any]]) -> go.Figure:
    """Create an interactive network diagram showing source to destination mappings"""
    
    # Create graph
    G = nx.Graph()
    
    # Group mappings by source column
    source_column_groups = defaultdict(list)
    for mapping in mappings:
        source_columns = mapping.get('source_columns', [])
        for col in source_columns:
            source_column_groups[col].append(mapping)
    
    # Add nodes and edges
    node_colors = []
    node_sizes = []
    node_text = []
    edge_traces = []
    
    # Position nodes
    pos = {}
    y_source = 0
    y_dest = 0
    
    # Add source nodes (left side)
    for i, source_col in enumerate(source_column_groups.keys()):
        G.add_node(f"src_{source_col}", type='source', label=source_col)
        pos[f"src_{source_col}"] = (-2, i * 0.5)
    
    # Add destination nodes (right side) and edges
    dest_tables = set()
    for source_col, column_mappings in source_column_groups.items():
        for mapping in column_mappings:
            dest_table = mapping.get('destination_table', 'Unknown')
            dest_tables.add(dest_table)
    
    for i, dest_table in enumerate(dest_tables):
        G.add_node(f"dest_{dest_table}", type='destination', label=dest_table)
        pos[f"dest_{dest_table}"] = (2, i * 0.5)
    
    # Add edges with confidence as weight
    for source_col, column_mappings in source_column_groups.items():
        for mapping in column_mappings:
            dest_table = mapping.get('destination_table', 'Unknown')
            confidence = mapping.get('confidence', 0)
            mapping_type = mapping.get('mapping_type', 'attribute')
            
            G.add_edge(f"src_{source_col}", f"dest_{dest_table}", 
                      weight=confidence, mapping_type=mapping_type)
    
    # Create plotly figure
    fig = go.Figure()
    
    # Add edges
    for edge in G.edges(data=True):
        x0, y0 = pos[edge[0]]
        x1, y1 = pos[edge[1]]
        confidence = edge[2]['weight']
        mapping_type = edge[2]['mapping_type']
        
        # Color based on mapping type
        color_map = {
            'primary_key': '#FF6B6B',
            'foreign_key': '#4ECDC4', 
            'attribute': '#45B7D1',
            'reference': '#96CEB4'
        }
        color = color_map.get(mapping_type, '#95A5A6')
        
        # Line width based on confidence
        width = max(1, confidence * 5)
        
        fig.add_trace(go.Scatter(
            x=[x0, x1, None],
            y=[y0, y1, None],
            mode='lines',
            line=dict(color=color, width=width),
            hovertemplate=f"Type: {mapping_type}<br>Confidence: {confidence:.2f}<extra></extra>",
            showlegend=False
        ))
    
    # Add source nodes
    for node, data in G.nodes(data=True):
        if data['type'] == 'source':
            x, y = pos[node]
            fig.add_trace(go.Scatter(
                x=[x], y=[y],
                mode='markers+text',
                marker=dict(size=20, color='#3498DB', symbol='circle'),
                text=[data['label']],
                textposition='middle left',
                hovertemplate=f"Source: {data['label']}<extra></extra>",
                showlegend=False
            ))
    
    # Add destination nodes
    for node, data in G.nodes(data=True):
        if data['type'] == 'destination':
            x, y = pos[node]
            fig.add_trace(go.Scatter(
                x=[x], y=[y],
                mode='markers+text',
                marker=dict(size=20, color='#E74C3C', symbol='square'),
                text=[data['label']],
                textposition='middle right',
                hovertemplate=f"Destination: {data['label']}<extra></extra>",
                showlegend=False
            ))
    
    # Update layout
    fig.update_layout(
        title="🔗 Data Mapping Network Diagram",
        showlegend=False,
        hovermode='closest',
        margin=dict(b=20, l=5, r=5, t=40),
        annotations=[
            dict(text="Source Columns", x=-2, y=len(source_column_groups) * 0.25 + 0.5,
                 xref="x", yref="y", showarrow=False, font=dict(size=16, color="blue")),
            dict(text="Destination Tables", x=2, y=len(dest_tables) * 0.25 + 0.5,
                 xref="x", yref="y", showarrow=False, font=dict(size=16, color="red"))
        ],
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        plot_bgcolor='white',
        height=600
    )
    
    return fig

def create_confidence_distribution_chart(mappings: List[Dict[str, Any]]) -> go.Figure:
    """Create a confidence distribution chart"""
    
    confidences = [mapping.get('confidence', 0) for mapping in mappings]
    
    fig = go.Figure()
    
    # Add histogram
    fig.add_trace(go.Histogram(
        x=confidences,
        nbinsx=10,
        marker_color='#3498DB',
        opacity=0.7,
        name='Mapping Confidence'
    ))
    
    # Add vertical lines for thresholds
    fig.add_vline(x=0.8, line_dash="dash", line_color="green", 
                  annotation_text="High Confidence (0.8+)")
    fig.add_vline(x=0.6, line_dash="dash", line_color="orange", 
                  annotation_text="Medium Confidence (0.6+)")
    
    fig.update_layout(
        title="📊 Mapping Confidence Distribution",
        xaxis_title="Confidence Score",
        yaxis_title="Number of Mappings",
        showlegend=False,
        height=400
    )
    
    return fig

def create_mapping_type_chart(mappings: List[Dict[str, Any]]) -> go.Figure:
    """Create a pie chart showing mapping types distribution"""
    
    type_counts = defaultdict(int)
    for mapping in mappings:
        mapping_type = mapping.get('mapping_type', 'unknown')
        type_counts[mapping_type] += 1
    
    labels = list(type_counts.keys())
    values = list(type_counts.values())
    
    colors = {
        'primary_key': '#FF6B6B',
        'foreign_key': '#4ECDC4',
        'attribute': '#45B7D1',
        'reference': '#96CEB4',
        'unknown': '#95A5A6'
    }
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        marker_colors=[colors.get(label, '#95A5A6') for label in labels],
        textinfo='label+percent',
        textposition='inside'
    )])
    
    fig.update_layout(
        title="🎯 Mapping Types Distribution",
        height=400
    )
    
    return fig

def create_one_to_many_summary_chart(mappings: List[Dict[str, Any]]) -> go.Figure:
    """Create a bar chart showing one-to-many relationships"""
    
    # Group mappings by source column
    source_column_groups = defaultdict(list)
    for mapping in mappings:
        source_columns = mapping.get('source_columns', [])
        for col in source_columns:
            source_column_groups[col].append(mapping)
    
    # Count destinations per source column
    one_to_many_data = []
    for source_col, column_mappings in source_column_groups.items():
        count = len(column_mappings)
        if count > 1:  # Only show one-to-many relationships
            avg_confidence = sum(m.get('confidence', 0) for m in column_mappings) / count
            one_to_many_data.append({
                'source_column': source_col,
                'destination_count': count,
                'avg_confidence': avg_confidence
            })
    
    if not one_to_many_data:
        # Create empty chart with message
        fig = go.Figure()
        fig.add_annotation(
            x=0.5, y=0.5,
            text="No one-to-many relationships found",
            showarrow=False,
            font=dict(size=16)
        )
        fig.update_layout(
            title="🔗 One-to-Many Relationships",
            height=400,
            xaxis=dict(visible=False),
            yaxis=dict(visible=False)
        )
        return fig
    
    # Sort by destination count
    one_to_many_data.sort(key=lambda x: x['destination_count'], reverse=True)
    
    source_cols = [item['source_column'] for item in one_to_many_data]
    dest_counts = [item['destination_count'] for item in one_to_many_data]
    confidences = [item['avg_confidence'] for item in one_to_many_data]
    
    # Create color scale based on confidence
    colors = ['rgb(255,99,99)' if c < 0.6 else 'rgb(255,206,84)' if c < 0.8 else 'rgb(75,192,192)' 
              for c in confidences]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=source_cols,
        y=dest_counts,
        marker_color=colors,
        text=[f"Avg: {c:.2f}" for c in confidences],
        textposition='outside',
        hovertemplate="<b>%{x}</b><br>Destinations: %{y}<br>Avg Confidence: %{text}<extra></extra>"
    ))
    
    fig.update_layout(
        title="🔗 One-to-Many Relationships Summary",
        xaxis_title="Source Columns",
        yaxis_title="Number of Destinations",
        height=400,
        xaxis_tickangle=-45
    )
    
    return fig

def display_schema_with_spinner(schema_type="source"):
    """Display schema with loading spinner"""
    if schema_type == "source":
        if 'source_schema' not in st.session_state or not st.session_state.source_schema:
            st.info("📁 No source schema loaded. Please upload an Excel file.")
            return
        
        schema = st.session_state.source_schema
        st.success(f"✅ Source schema loaded: {len(schema)} tables")
        
        for table_name, columns in schema.items():
            with st.expander(f"📊 {table_name} ({len(columns)} columns)"):
                df = pd.DataFrame([{"Column": col, "Type": "string"} for col in columns])
                st.dataframe(df, use_container_width=True)
                
    else:  # destination
        if 'destination_schema' not in st.session_state or not st.session_state.destination_schema:
            st.info("🔄 Loading destination schema...")
            with st.spinner("Connecting to database..."):
                load_destination_schema()
            st.rerun()
            return
        
        schema = st.session_state.destination_schema
        st.success(f"✅ Destination schema loaded: {len(schema)} tables")
        
        for table_name, columns in schema.items():
            with st.expander(f"🗄️ {table_name} ({len(columns)} columns)"):
                if isinstance(columns, dict):
                    df = pd.DataFrame([{"Column": col, "Type": dtype} for col, dtype in columns.items()])
                    st.dataframe(df, use_container_width=True)
                else:
                    st.write("Schema format not recognized")

def main():
    st.title("🚀 Data Migration Pipeline")
    st.markdown("AI-powered schema mapping and data migration tool")
    
    # Sidebar for navigation with debug info
    with st.sidebar:
        st.header("📋 Navigation")
        page = st.selectbox("Choose a page:", [
            "📤 File Upload",
            "🔍 Schema Review",
            "🔗 Generate Mappings", 
            "📊 View Results"
        ])
        
        st.write("---")
        st.write("**🔍 Debug Info:**")
        st.write(f"✅ Source loaded: {'source_schema' in st.session_state and bool(st.session_state.source_schema)}")
        st.write(f"✅ Dest loaded: {'destination_schema' in st.session_state and bool(st.session_state.destination_schema)}")
        st.write(f"✅ File processed: {st.session_state.get('uploaded_file_processed', False)}")
        
        if 'source_schema' in st.session_state and st.session_state.source_schema:
            st.write(f"📊 Source tables: {len(st.session_state.source_schema)}")
            
            # Show table descriptions status
            if st.session_state.source_table_descriptions:
                filled_count = sum(1 for desc in st.session_state.source_table_descriptions.values() if desc)
                total_count = len(st.session_state.source_schema)
                st.write(f"📝 Descriptions: {filled_count}/{total_count}")
            else:
                st.write("📝 Descriptions: 0/0")
                
        if 'destination_schema' in st.session_state and st.session_state.destination_schema:
            st.write(f"🗄️ Dest tables: {len(st.session_state.destination_schema)}")
            
        # Cache Management Section
        st.write("---")
        st.write("**💾 Cache Management:**")
        
        # Show cache info
        cache_info = schema_cache.get_cache_info()
        if cache_info['cache_count'] > 0:
            st.write(f"📁 Cached schemas: {cache_info['cache_count']}")
            
            # Show details of cached schemas
            for cached_schema in cache_info['cached_schemas']:
                age_hours = cached_schema['age_hours']
                if age_hours < 1:
                    age_str = f"{int(age_hours * 60)}m"
                else:
                    age_str = f"{int(age_hours)}h"
                st.write(f"  • {cached_schema['table_count']} tables ({age_str} old)")
        else:
            st.write("📁 No cached schemas")
            
        # Cache control buttons
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 Refresh", help="Force refresh destination schema from database"):
                if 'destination_schema' in st.session_state:
                    del st.session_state.destination_schema
                load_destination_schema(force_refresh=True)
                st.rerun()
                
        with col2:
            if st.button("🗑️ Clear Cache", help="Clear all cached schemas"):
                if schema_cache.clear_cache():
                    st.success("Cache cleared!")
                    if 'destination_schema' in st.session_state:
                        del st.session_state.destination_schema
                    st.rerun()
                else:
                    st.error("Failed to clear cache")
    
    # Page content with loading indicator
    with st.spinner(f"Loading {page}..."):
        time.sleep(0.2)  # Brief pause to show spinner
        
        if page == "📤 File Upload":
            st.header("📤 File Upload & Schema")
            
            # File upload section
            uploaded_file = st.file_uploader(
                "Choose an Excel file",
                type=['xlsx', 'xls'],
                help="Upload your Excel file. Each sheet will be treated as a source table."
            )
            
            if uploaded_file is not None:
                st.success(f"📁 File ready: {uploaded_file.name}")
                
                if st.button("🚀 Process File", type="primary"):
                    if process_uploaded_file(uploaded_file):
                        st.success("✅ File processed successfully!")
                        st.balloons()
                    else:
                        st.error("❌ Failed to process file")
            
            # Show source schema if available
            if st.session_state.get('uploaded_file_processed', False):
                st.subheader("📊 Source Schema")
                display_schema_with_spinner("source")
                
                # Table descriptions section
                st.subheader("📝 Table Descriptions")
                st.info("💡 Adding descriptions helps improve mapping accuracy by providing business context!")
                
                # Create form for table descriptions
                with st.form("table_descriptions_form"):
                    st.write("**Describe the purpose of each table:**")
                    
                    # Create input fields for each source table
                    descriptions = {}
                    for table_name in st.session_state.source_schema.keys():
                        current_description = st.session_state.source_table_descriptions.get(table_name, "")
                        description = st.text_area(
                            f"📋 {table_name}",
                            value=current_description,
                            placeholder=f"e.g., This table contains user profile information including personal details and contact info...",
                            help=f"Describe what data the '{table_name}' table contains and its business purpose",
                            key=f"desc_{table_name}"
                        )
                        descriptions[table_name] = description.strip()
                    
                    # Submit button
                    submitted = st.form_submit_button("💾 Save Descriptions", type="primary")
                    
                    if submitted:
                        # Save descriptions to session state
                        st.session_state.source_table_descriptions = descriptions
                        
                        # Count non-empty descriptions
                        filled_count = sum(1 for desc in descriptions.values() if desc)
                        total_count = len(descriptions)
                        
                        st.success(f"✅ Saved descriptions for {filled_count}/{total_count} tables!")
                        
                        if filled_count < total_count:
                            st.warning(f"⚠️ Consider adding descriptions for all tables to improve mapping accuracy")
                        
                        st.rerun()
                
                # Show current description status
                if st.session_state.source_table_descriptions:
                    filled_count = sum(1 for desc in st.session_state.source_table_descriptions.values() if desc)
                    total_count = len(st.session_state.source_schema)
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("📝 Descriptions Added", f"{filled_count}/{total_count}")
                    with col2:
                        completion = (filled_count / total_count) * 100 if total_count > 0 else 0
                        st.metric("📊 Completion", f"{completion:.0f}%")
            
            # Load destination schema button
            st.subheader("🎯 Destination Schema")
            col1, col2 = st.columns([2, 1])
            with col1:
                if st.button("⚡ Load Destination Schema", type="secondary", help="Load from cache if available"):
                    load_destination_schema()
                    st.rerun()
            with col2:
                if st.button("🔄", help="Force refresh from database"):
                    load_destination_schema(force_refresh=True)
                    st.rerun()
            
            # Show destination schema if available
            if 'destination_schema' in st.session_state and st.session_state.destination_schema:
                display_schema_with_spinner("destination")
                
                # Show cache status
                st.subheader("💾 Cache Status")
                cache_info = schema_cache.get_cache_info()
                if cache_info['cache_count'] > 0:
                    latest_cache = max(cache_info['cached_schemas'], key=lambda x: x['age_hours'])
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("📁 Cached Schemas", cache_info['cache_count'])
                    with col2:
                        age_hours = latest_cache['age_hours']
                        if age_hours < 1:
                            age_str = f"{int(age_hours * 60)} minutes"
                        else:
                            age_str = f"{age_hours:.1f} hours"
                        st.metric("⏰ Latest Cache Age", age_str)
                    with col3:
                        st.metric("🗄️ Tables in Cache", latest_cache['table_count'])
                else:
                    st.info("No schemas currently cached")
        
        elif page == "🔍 Schema Review":
            st.header("🔍 Schema Review")
            
            # Check prerequisites
            if 'source_schema' not in st.session_state or not st.session_state.source_schema:
                st.warning("⚠️ Please upload an Excel file first!")
                st.info("👈 Go to 'File Upload' page to upload your file")
                return
            
            if 'destination_schema' not in st.session_state or not st.session_state.destination_schema:
                st.warning("⚠️ Please load destination schema first!")
                if st.button("🔄 Load Now"):
                    with st.spinner("Loading destination schema..."):
                        load_destination_schema()
                    st.rerun()
                return
            
            # Schema comparison
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("📤 Source Schema")
                display_schema_with_spinner("source")
            
            with col2:
                st.subheader("📥 Destination Schema")
                display_schema_with_spinner("destination")
            
            # Comparison metrics
            st.subheader("⚖️ Schema Comparison")
            source_count = len(st.session_state.source_schema)
            dest_count = len(st.session_state.destination_schema)
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("📤 Source Tables", source_count)
            with col2:
                st.metric("📥 Destination Tables", dest_count)
            with col3:
                if source_count > 0 and dest_count > 0:
                    ratio = min(source_count/dest_count, dest_count/source_count) * 100
                    st.metric("🎯 Compatibility", f"{ratio:.1f}%")
        
        elif page == "🔗 Generate Mappings":
            st.header("🔗 Generate Mappings")
            
            # Check prerequisites
            missing_requirements = []
            if 'source_schema' not in st.session_state or not st.session_state.source_schema:
                missing_requirements.append("Source schema (upload Excel file)")
            if 'destination_schema' not in st.session_state or not st.session_state.destination_schema:
                missing_requirements.append("Destination schema")
            
            if missing_requirements:
                st.error("❌ Missing requirements:")
                for req in missing_requirements:
                    st.write(f"• {req}")
                st.info("👈 Complete the File Upload and Schema Review steps first")
                return
            
            st.success("✅ Ready to generate mappings!")
            
            # Show table description status
            if st.session_state.source_table_descriptions:
                filled_count = sum(1 for desc in st.session_state.source_table_descriptions.values() if desc)
                total_count = len(st.session_state.source_schema)
                completion = (filled_count / total_count) * 100 if total_count > 0 else 0
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("📝 Table Descriptions", f"{filled_count}/{total_count}")
                with col2:
                    st.metric("📊 Completion", f"{completion:.0f}%")
                with col3:
                    if completion >= 80:
                        st.success("🎯 Excellent!")
                    elif completion >= 50:
                        st.warning("⚠️ Good")
                    else:
                        st.error("❌ Add more")
                
                if completion < 100:
                    st.info("💡 **Tip**: Adding descriptions for all tables significantly improves mapping accuracy!")
            else:
                st.warning("⚠️ No table descriptions provided. Consider adding them in the File Upload section for better mapping quality.")
            
            # Configuration
            confidence_threshold = st.slider("Confidence Threshold", 0.0, 1.0, 0.8, 0.1)
            
            if st.button("🚀 Generate Mappings", type="primary"):
                if not hasattr(st.session_state, 'uploaded_file_data'):
                    st.error("❌ File data not found. Please re-upload your file.")
                    return
                
                # Save file temporarily
                temp_file_path = "temp_pipeline_file.xlsx"
                
                try:
                    with open(temp_file_path, "wb") as f:
                        f.write(st.session_state.uploaded_file_data)
                    
                    with st.spinner("🔄 Generating mappings..."):
                        progress_bar = st.progress(0)
                        status_text = st.empty()
                        
                        # Progress simulation
                        steps = [
                            (20, "🔍 Analyzing source schema..."),
                            (40, "🎯 Finding candidate matches..."),
                            (60, "� Identifying one-to-many relationships..."),
                            (80, "🤖 Generating AI mappings..."),
                            (100, "✅ Finalizing results...")
                        ]
                        
                        for progress, message in steps:
                            status_text.text(message)
                            progress_bar.progress(progress)
                            time.sleep(1)
                        
                        # Run actual pipeline
                        table_descriptions = st.session_state.source_table_descriptions  # Use the collected descriptions
                        results = asyncio.run(run_pipeline_async(
                            temp_file_path, 
                            table_descriptions,
                            None  # Use cached schema instead of passing the dict
                        ))
                        
                        status_text.empty()
                        progress_bar.empty()
                        
                        if results and results.get('status') == 'completed':
                            st.success("✅ Mappings generated successfully!")
                            st.session_state.pipeline_results = results
                            
                            # Extract and store mappings from one-to-many mapping stage
                            stages = results.get('stages', {})
                            mappings = []
                            
                            # Check for one_to_many_mapping stage (new approach)
                            if 'one_to_many_mapping' in stages:
                                mapping_stage = stages['one_to_many_mapping']
                                if mapping_stage.get('status') == 'completed':
                                    # Read mappings from the output file
                                    output_file = mapping_stage.get('output_file')
                                    if output_file and os.path.exists(output_file):
                                        try:
                                            with open(output_file, 'r') as f:
                                                mappings = json.load(f)
                                            logger.info(f"Loaded {len(mappings)} one-to-many mappings from {output_file}")
                                        except Exception as e:
                                            logger.error(f"Failed to load mappings from file: {e}")
                                            st.error(f"Failed to load mappings from file: {e}")
                            
                            # Fallback: Check for individual_column_mapping stage
                            elif 'individual_column_mapping' in stages:
                                mapping_stage = stages['individual_column_mapping']
                                if mapping_stage.get('status') == 'completed':
                                    # Read mappings from the output file
                                    output_file = mapping_stage.get('output_file')
                                    if output_file and os.path.exists(output_file):
                                        try:
                                            with open(output_file, 'r') as f:
                                                mappings = json.load(f)
                                            logger.info(f"Loaded {len(mappings)} mappings from {output_file}")
                                        except Exception as e:
                                            logger.error(f"Failed to load mappings from file: {e}")
                                            st.error(f"Failed to load mappings from file: {e}")
                            
                            # Fallback: Check for old mapping_generation stage
                            elif 'mapping_generation' in stages:
                                mapping_stage = stages['mapping_generation']
                                mappings = mapping_stage.get('mappings', [])
                            
                            st.session_state.mappings = mappings
                            
                            st.balloons()
                            st.info(f"Generated {len(mappings)} mappings")
                            
                            # Show one-to-many statistics if available
                            if 'stages' in results and 'one_to_many_mapping' in results['stages']:
                                stage_info = results['stages']['one_to_many_mapping']
                                if 'one_to_many_columns' in stage_info and 'source_column_stats' in stage_info:
                                    one_to_many_count = stage_info['one_to_many_columns']
                                    if one_to_many_count > 0:
                                        st.success(f"🔗 Found {one_to_many_count} columns with one-to-many mappings!")
                                        
                                        # Show top columns with most mappings
                                        source_stats = stage_info['source_column_stats']
                                        top_columns = sorted(source_stats.items(), key=lambda x: x[1], reverse=True)[:5]
                                        st.write("**Top one-to-many columns:**")
                                        for col, count in top_columns:
                                            if count > 1:
                                                st.write(f"• {col}: {count} destinations")
                                    else:
                                        st.info("ℹ️ No one-to-many relationships found")
                        else:
                            st.error("❌ Failed to generate mappings")
                            if results and 'error' in results:
                                st.error(f"Error: {results['error']}")
                
                except Exception as e:
                    st.error(f"❌ Pipeline error: {e}")
                finally:
                    if os.path.exists(temp_file_path):
                        os.remove(temp_file_path)
            
            # Show existing mappings
            if st.session_state.mappings:
                st.subheader("📋 Generated One-to-Many Mappings")
                
                # Group mappings by source column to show one-to-many relationships
                source_column_groups = defaultdict(list)
                
                for mapping in st.session_state.mappings:
                    source_columns = mapping.get('source_columns', [])
                    for col in source_columns:
                        source_column_groups[col].append(mapping)
                
                # Display grouped mappings
                for source_column, column_mappings in source_column_groups.items():
                    mapping_count = len(column_mappings)
                    
                    if mapping_count > 1:
                        # One-to-many mapping
                        dest_tables = [m.get('destination_table', 'Unknown') for m in column_mappings]
                        avg_confidence = sum(m.get('confidence', 0) for m in column_mappings) / mapping_count
                        
                        with st.expander(f"🔗 ONE-TO-MANY: {source_column} → {mapping_count} destinations (Avg Confidence: {avg_confidence:.2f})"):
                            st.info(f"**Source Column:** {source_column}")
                            st.write(f"**Maps to {mapping_count} destinations:**")
                            
                            for i, mapping in enumerate(column_mappings, 1):
                                confidence = mapping.get('confidence', 0)
                                dest_table = mapping.get('destination_table', 'Unknown')
                                dest_columns = mapping.get('destination_columns', [])
                                mapping_type = mapping.get('mapping_type', 'attribute')
                                
                                col1, col2 = st.columns([3, 1])
                                with col1:
                                    st.write(f"**{i}. {dest_table}**")
                                    if dest_columns:
                                        st.write(f"   → {', '.join(dest_columns)} ({mapping_type})")
                                    st.write(f"   *{mapping.get('rationale', 'No rationale')}*")
                                with col2:
                                    confidence_color = "🟢" if confidence >= 0.8 else "🟡" if confidence >= 0.6 else "🔴"
                                    st.metric("Confidence", f"{confidence:.2f}", delta=None)
                                    st.write(confidence_color)
                                st.write("---")
                    else:
                        # Single mapping
                        mapping = column_mappings[0]
                        confidence = mapping.get('confidence', 0)
                        dest_table = mapping.get('destination_table', 'Unknown')
                        
                        with st.expander(f"Mapping: {source_column} → {dest_table} (Confidence: {confidence:.2f})"):
                            st.json(mapping)
        
        elif page == "📊 View Results":
            st.header("📊 Pipeline Results")
            
            if not st.session_state.pipeline_results:
                st.warning("⚠️ No results available. Please generate mappings first!")
                return
            
            results = st.session_state.pipeline_results
            status = results.get('status', 'unknown')
            
            if status == 'completed':
                st.success(f"✅ Pipeline Status: {status.upper()}")
            else:
                st.error(f"❌ Pipeline Status: {status.upper()}")
            
            # Show mappings with visualizations
            if st.session_state.mappings:
                # Overview metrics
                st.subheader(f"� Mapping Overview")
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Mappings", len(st.session_state.mappings))
                with col2:
                    high_conf = len([m for m in st.session_state.mappings if m.get('confidence', 0) >= 0.8])
                    st.metric("High Confidence", high_conf)
                with col3:
                    avg_conf = sum(m.get('confidence', 0) for m in st.session_state.mappings) / len(st.session_state.mappings)
                    st.metric("Avg Confidence", f"{avg_conf:.2f}")
                with col4:
                    # Count one-to-many relationships
                    source_column_groups = defaultdict(list)
                    for mapping in st.session_state.mappings:
                        source_columns = mapping.get('source_columns', [])
                        for col in source_columns:
                            source_column_groups[col].append(mapping)
                    one_to_many_count = len([col for col, mappings in source_column_groups.items() if len(mappings) > 1])
                    st.metric("One-to-Many Columns", one_to_many_count)
                
                # Visualization tabs
                st.subheader("🎨 Visual Analysis")
                viz_tab1, viz_tab2, viz_tab3, viz_tab4, viz_tab5 = st.tabs([
                    "🔗 Network Diagram", 
                    "📊 Confidence Distribution", 
                    "🎯 Mapping Types", 
                    "🔗 One-to-Many Summary",
                    "�📋 Detailed List"
                ])
                
                with viz_tab1:
                    st.write("**Interactive network diagram showing source-to-destination relationships**")
                    try:
                        network_fig = create_mapping_network_diagram(st.session_state.mappings)
                        st.plotly_chart(network_fig, use_container_width=True)
                    except Exception as e:
                        st.error(f"Error creating network diagram: {e}")
                        st.info("Fallback: Network visualization requires valid mapping data")
                
                with viz_tab2:
                    st.write("**Distribution of confidence scores across all mappings**")
                    try:
                        conf_fig = create_confidence_distribution_chart(st.session_state.mappings)
                        st.plotly_chart(conf_fig, use_container_width=True)
                        
                        # Additional confidence insights
                        confidences = [m.get('confidence', 0) for m in st.session_state.mappings]
                        high_conf_count = len([c for c in confidences if c >= 0.8])
                        medium_conf_count = len([c for c in confidences if 0.6 <= c < 0.8])
                        low_conf_count = len([c for c in confidences if c < 0.6])
                        
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.success(f"🟢 High (≥0.8): {high_conf_count}")
                        with col2:
                            st.warning(f"🟡 Medium (0.6-0.8): {medium_conf_count}")
                        with col3:
                            st.error(f"🔴 Low (<0.6): {low_conf_count}")
                            
                    except Exception as e:
                        st.error(f"Error creating confidence chart: {e}")
                
                with viz_tab3:
                    st.write("**Breakdown of mapping types (primary key, foreign key, attribute, etc.)**")
                    try:
                        type_fig = create_mapping_type_chart(st.session_state.mappings)
                        st.plotly_chart(type_fig, use_container_width=True)
                        
                        # Type explanations
                        st.info("""
                        **Mapping Types Explained:**
                        - 🔴 **Primary Key**: Direct identity mappings (e.g., Student ID → Student ID)
                        - 🟢 **Foreign Key**: Reference relationships (e.g., Student ID → Student_FK)
                        - 🔵 **Attribute**: Data attributes (e.g., Name → FirstName)
                        - 🟦 **Reference**: Cross-reference mappings
                        """)
                        
                    except Exception as e:
                        st.error(f"Error creating mapping types chart: {e}")
                
                with viz_tab4:
                    st.write("**Source columns that map to multiple destination tables**")
                    try:
                        one_to_many_fig = create_one_to_many_summary_chart(st.session_state.mappings)
                        st.plotly_chart(one_to_many_fig, use_container_width=True)
                        
                        # Show detailed one-to-many breakdown
                        source_column_groups = defaultdict(list)
                        for mapping in st.session_state.mappings:
                            source_columns = mapping.get('source_columns', [])
                            for col in source_columns:
                                source_column_groups[col].append(mapping)
                        
                        one_to_many_details = []
                        for source_col, mappings in source_column_groups.items():
                            if len(mappings) > 1:
                                dest_tables = [m.get('destination_table', 'Unknown') for m in mappings]
                                avg_conf = sum(m.get('confidence', 0) for m in mappings) / len(mappings)
                                one_to_many_details.append({
                                    'Source Column': source_col,
                                    'Destinations': len(mappings),
                                    'Destination Tables': ', '.join(dest_tables),
                                    'Avg Confidence': f"{avg_conf:.2f}"
                                })
                        
                        if one_to_many_details:
                            st.write("**One-to-Many Relationships Detail:**")
                            df_one_to_many = pd.DataFrame(one_to_many_details)
                            st.dataframe(df_one_to_many, use_container_width=True)
                        else:
                            st.info("No one-to-many relationships found in current mappings")
                            
                    except Exception as e:
                        st.error(f"Error creating one-to-many chart: {e}")
                
                with viz_tab5:
                    st.write("**Detailed list view of all mappings**")
                    
                    # Filter options
                    col1, col2 = st.columns(2)
                    with col1:
                        confidence_filter = st.selectbox(
                            "Filter by Confidence:",
                            ["All", "High (≥0.8)", "Medium (0.6-0.8)", "Low (<0.6)"]
                        )
                    with col2:
                        mapping_type_filter = st.selectbox(
                            "Filter by Type:",
                            ["All"] + list(set(m.get('mapping_type', 'unknown') for m in st.session_state.mappings))
                        )
                    
                    # Apply filters
                    filtered_mappings = st.session_state.mappings
                    
                    if confidence_filter != "All":
                        if confidence_filter == "High (≥0.8)":
                            filtered_mappings = [m for m in filtered_mappings if m.get('confidence', 0) >= 0.8]
                        elif confidence_filter == "Medium (0.6-0.8)":
                            filtered_mappings = [m for m in filtered_mappings if 0.6 <= m.get('confidence', 0) < 0.8]
                        elif confidence_filter == "Low (<0.6)":
                            filtered_mappings = [m for m in filtered_mappings if m.get('confidence', 0) < 0.6]
                    
                    if mapping_type_filter != "All":
                        filtered_mappings = [m for m in filtered_mappings if m.get('mapping_type', 'unknown') == mapping_type_filter]
                    
                    st.write(f"**Showing {len(filtered_mappings)} of {len(st.session_state.mappings)} mappings**")
                    
                    for i, mapping in enumerate(filtered_mappings, 1):
                        confidence = mapping.get('confidence', 0)
                        mapping_type = mapping.get('mapping_type', 'unknown')
                        
                        # Color code confidence
                        conf_color = "🟢" if confidence >= 0.8 else "🟡" if confidence >= 0.6 else "🔴"
                        
                        # Type icon
                        type_icon = {
                            'primary_key': '🔑',
                            'foreign_key': '🔗',
                            'attribute': '📝',
                            'reference': '🔄'
                        }.get(mapping_type, '❓')
                        
                        with st.expander(f"{conf_color} {type_icon} Mapping {i}: {', '.join(mapping.get('source_columns', []))} → {mapping.get('destination_table', 'Unknown')} ({confidence:.2f})"):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write("**Source:**")
                                source_columns = mapping.get('source_columns', [])
                                if source_columns:
                                    st.write(f"Columns: {', '.join(source_columns)}")
                                else:
                                    st.write("Columns: Unknown")
                            with col2:
                                st.write("**Destination:**")
                                st.write(f"Table: {mapping.get('destination_table', 'Unknown')}")
                                dest_columns = mapping.get('destination_columns', [])
                                if dest_columns:
                                    st.write(f"Columns: {', '.join(dest_columns)}")
                                else:
                                    st.write("Columns: Unknown")
                            
                            st.write(f"**Mapping Type:** {mapping_type}")
                            st.write(f"**Confidence:** {confidence:.2f}")
                            st.write(f"**Rationale:** {mapping.get('rationale', 'No rationale provided')}")
            
            # Export options
            st.subheader("💾 Export Results")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("📄 Download Mappings JSON"):
                    mappings_json = json.dumps(st.session_state.mappings, indent=2)
                    st.download_button(
                        label="Download JSON",
                        data=mappings_json,
                        file_name=f"mappings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                        mime="application/json"
                    )
            with col2:
                if st.button("📊 Download Summary Report"):
                    # Create summary report
                    summary_data = []
                    for mapping in st.session_state.mappings:
                        summary_data.append({
                            'Source_Columns': ', '.join(mapping.get('source_columns', [])),
                            'Destination_Table': mapping.get('destination_table', ''),
                            'Destination_Columns': ', '.join(mapping.get('destination_columns', [])),
                            'Mapping_Type': mapping.get('mapping_type', ''),
                            'Confidence': mapping.get('confidence', 0),
                            'Rationale': mapping.get('rationale', '')
                        })
                    
                    df_summary = pd.DataFrame(summary_data)
                    csv = df_summary.to_csv(index=False)
                    st.download_button(
                        label="Download CSV",
                        data=csv,
                        file_name=f"mapping_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv"
                    )

if __name__ == "__main__":
    main()
