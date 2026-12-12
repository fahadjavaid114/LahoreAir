#!/bin/bash
set -e

echo "===================================================="
echo "Starting LahoreAir Full-Stack Application"
echo "===================================================="

# Trap to kill both processes on exit
trap "trap - SIGTERM && kill -- -$$" SIGINT SIGTERM EXIT

# Start backend
cd backend
if [ ! -d "venv" ]; then
    python3 -m venv venv
    ./venv/bin/pip install -r requirements.txt
fi
./venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
cd ..

# Start frontend
cd frontend
if [ ! -d "node_modules" ]; then
    npm install
fi
npm run dev &
FRONTEND_PID=$!
cd ..

echo "Dashboard running at: http://localhost:5173"
echo "API running at:       http://localhost:8000"

wait
