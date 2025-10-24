#!/bin/bash

echo "Checking Docker setup..."

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker Desktop first."
    exit 1
fi

# Check if Docker daemon is running
if ! docker info &> /dev/null; then
    echo "❌ Docker daemon is not running. Please start Docker Desktop."
    echo "   On Windows: Look for Docker Desktop in your system tray and start it."
    echo "   On Mac: Open Docker Desktop application."
    exit 1
fi

echo "✅ Docker is installed and running"

# Check if we're in the right directory
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ docker-compose.yml not found. Are you in the right directory?"
    echo "   Current directory: $(pwd)"
    exit 1
fi

echo "✅ Found docker-compose.yml"

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found. Creating from example..."
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo "   Please edit .env file with your actual API keys"
    else
        echo "❌ No .env.example file found either. Please create .env file manually."
    fi
fi

echo "Attempting to build Docker images..."
docker compose build

if [ $? -eq 0 ]; then
    echo "✅ Docker build successful!"
    echo ""
    echo "You can now run the application using:"
    echo "   API server:     docker compose up api"
    echo "   CLI mode:       docker compose run --rm cli"
    echo "   Single query:   docker compose run --rm cli python company_agent.py -c \"Company\" -o \"objective\""
else
    echo "❌ Docker build failed. Please check the error messages above."
fi
