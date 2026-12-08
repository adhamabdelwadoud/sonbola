@echo off
REM Starts backend (8000) and frontend (5173). Requires Python 3.11+ and Node 20+.
if not exist .env copy .env.example .env
start "Sanbula API" cmd /k "cd backend && python -m uvicorn app.main:app --port 8000"
start "Sanbula Web" cmd /k "cd frontend && npm install && npm run dev"
timeout /t 8 >nul
start http://localhost:5173
