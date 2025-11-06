#!/bin/bash
# Quick setup script for Synthetic Data Generator

echo "🔮 Synthetic Data Generator - Setup Script"
echo "=========================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cat > .env << EOF
# Google Cloud Platform Configuration
GCP_PROJECT_ID=your-project-id
GCP_REGION=us-central1
GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account-key.json

# Langfuse Configuration (Optional)
LANGFUSE_PUBLIC_KEY=your-langfuse-public-key
LANGFUSE_SECRET_KEY=your-langfuse-secret-key
LANGFUSE_HOST=https://cloud.langfuse.com

# PostgreSQL Configuration
POSTGRES_DB=synthetic_data_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
EOF
    echo "✅ Created .env file. Please update it with your credentials."
else
    echo "✅ .env file already exists."
fi

# Check if Docker is running
if docker info > /dev/null 2>&1; then
    echo "✅ Docker is running."
    
    # Start PostgreSQL
    echo "🐘 Starting PostgreSQL container..."
    docker-compose up -d postgres
    echo "✅ PostgreSQL started."
else
    echo "⚠️  Docker is not running. Please start Docker Desktop."
fi

# Check Python
if command -v python3 &> /dev/null; then
    echo "✅ Python 3 is installed."
    echo ""
    echo "📦 Installing Python dependencies..."
    pip3 install -r requirements.txt
    echo "✅ Dependencies installed."
else
    echo "❌ Python 3 is not installed. Please install Python 3.11 or later."
fi

echo ""
echo "🚀 Setup complete!"
echo ""
echo "Next steps:"
echo "1. Update .env file with your GCP and Langfuse credentials"
echo "2. Run: streamlit run app.py"
echo "3. Open http://localhost:8501 in your browser"
echo ""

