#!/bin/bash

# Data Migration Pipeline Web UI Launcher
# Launches the Streamlit web interface for the data migration pipeline

echo "🚀 Launching Data Migration Pipeline Web UI"
echo "=========================================="
echo

# Source environment if available
if [ -f ~/.bash_profile ]; then
    source ~/.bash_profile
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Check if required packages are installed
echo "📦 Checking dependencies..."
python3 -c "import streamlit; print('✅ Streamlit available')" 2>/dev/null || {
    echo "❌ Streamlit not found. Installing..."
    pip3 install streamlit==1.29.0
}

python3 -c "import plotly; print('✅ Plotly available')" 2>/dev/null || {
    echo "❌ Plotly not found. Installing..."
    pip3 install plotly==5.17.0
}

# Create necessary directories
echo "📁 Setting up directories..."
mkdir -p cache
mkdir -p logs
mkdir -p mappings
mkdir -p reports

# Set environment variables for Streamlit
export STREAMLIT_SERVER_PORT=8501
export STREAMLIT_SERVER_ADDRESS=0.0.0.0

echo "🌐 Starting web interface..."
echo "   URL: http://localhost:8501"
echo "   Press Ctrl+C to stop"
echo

# Launch Streamlit
streamlit run web_ui_clean.py --server.port 8501 --server.address 0.0.0.0