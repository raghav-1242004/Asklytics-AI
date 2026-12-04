@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Dependencies not set up. Run setup_windows.bat first.
  pause
  exit /b 1
)
if not exist "frontend\node_modules" (
  echo Frontend packages not installed. Run setup_windows.bat first.
  pause
  exit /b 1
)
echo Starting Asklytics AI backend and frontend...
start "Asklytics AI API" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
timeout /t 3 /nobreak >nul
start "Asklytics AI Frontend" /D "%~dp0frontend" cmd /k "npm run dev -- --host 127.0.0.1"
timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"
echo If the site does not load, check both opened terminal windows for errors.
