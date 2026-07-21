#!/bin/bash
# Enterprise On-Prem Agentic Platform Workspace Setup

set -e

echo "=== Initializing Platform Workspace ==="

# 1. Prepare environment variables
if [ ! -f .env ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
else
  echo ".env file already exists, skipping creation."
fi

# 2. Create local data directories for volumes
echo "Creating data directories..."
mkdir -p data/documents
mkdir -p data/qdrant
mkdir -p data/postgres
mkdir -p data/redis
mkdir -p data/ollama

# 3. Create logs directory
mkdir -p logs

echo "=== Setup completed successfully! ==="
echo "You can now run 'docker-compose up -d' to start the services."
