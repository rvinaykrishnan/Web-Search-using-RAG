#!/bin/bash

# RAG Web Application - Demo Setup Script

echo "=========================================="
echo "RAG Web Application - Demo Setup"
echo "=========================================="
echo ""

# Check if Ollama is running
echo "1. Checking Ollama server..."
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "   ✓ Ollama is running"
else
    echo "   ✗ Ollama is not running"
    echo "   Please start Ollama with: ollama serve"
    exit 1
fi

# Check if model is available
echo ""
echo "2. Checking embedding model..."
if ollama list | grep -q "nomic-embed-text"; then
    echo "   ✓ nomic-embed-text model is available"
else
    echo "   ✗ Model not found. Pulling..."
    ollama pull nomic-embed-text
fi

# Check Python dependencies
echo ""
echo "3. Checking Python dependencies..."
if python -c "import flask, flask_cors, bs4" 2>/dev/null; then
    echo "   ✓ Required packages are installed"
else
    echo "   ✗ Missing packages. Installing..."
    pip install flask flask-cors beautifulsoup4 requests
fi

# Create web_index directory
echo ""
echo "4. Setting up directories..."
mkdir -p web_index
echo "   ✓ Directories created"

# Start the web application
echo ""
echo "5. Starting web application..."
echo "   Access at: http://localhost:5000"
echo ""
echo "=========================================="
echo "To index demo websites, run:"
echo "  python index_demo_sites.py"
echo ""
echo "Or use the browser extension to index"
echo "pages automatically as you browse."
echo "=========================================="
echo ""

python web_app.py

