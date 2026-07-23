#!/bin/bash

echo "🚀 Starting Summetry Game Setup..."

# 1. Setup Backend
echo "📦 Setting up Python backend..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi
source .venv/bin/activate
pip install -r requirements.txt > /dev/null 2>&1

# 2. Setup Frontend
echo "📦 Setting up Node.js frontend..."
cd frontend
npm install > /dev/null 2>&1
cd ..

echo "✅ Setup complete! Booting servers..."
echo "Press Ctrl+C at any time to stop both servers."
echo "------------------------------------------------"

# 3. Run both servers concurrently
# Trap Ctrl+C to kill both background processes cleanly
trap 'kill 0' SIGINT

# Start backend in the background
cd backend
../.venv/bin/uvicorn app:app --reload --port 8000 &
BACKEND_PID=$!
cd ..

# Start frontend in the background
cd frontend
npm run dev -- --open &
FRONTEND_PID=$!
cd ..

# Wait for both processes
wait
