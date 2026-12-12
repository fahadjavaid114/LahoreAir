@echo off
echo ====================================================
echo Starting LahoreAir Full-Stack Application
echo ====================================================

REM Check if backend venv exists
if not exist "backend\venv\Scripts\python.exe" (
    echo Setting up Python environment...
    cd backend
    python -m venv venv
    venv\Scripts\pip install -r requirements.txt
    cd ..
)

echo Starting FastAPI Backend on http://localhost:8000 ...
start "LahoreAir Backend (FastAPI)" cmd /k "cd backend && venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

echo Starting React Frontend on http://localhost:5173 ...
start "LahoreAir Frontend (React Vite)" cmd /k "cd frontend && npm run dev"

echo.
echo ====================================================
echo LahoreAir is running!
echo Dashboard: http://localhost:5173
echo API Docs:  http://localhost:8000/docs
echo ====================================================
