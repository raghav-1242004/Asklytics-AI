$projectRoot = $PSScriptRoot

if (-not (Test-Path "$projectRoot\backend\.venv\Scripts\python.exe")) {
    Write-Host "Backend virtual environment not found. Run setup_windows.bat first." -ForegroundColor Red
    pause
    exit 1
}

if (-not (Test-Path "$projectRoot\frontend\node_modules")) {
    Write-Host "Frontend packages not installed. Run setup_windows.bat first." -ForegroundColor Red
    pause
    exit 1
}

Write-Host "Starting Asklytics AI Backend and Frontend..." -ForegroundColor Cyan

# Start API in a separate Command Prompt window
Start-Process cmd.exe -ArgumentList "/k", "cd /d `"$projectRoot\backend`" && `"$projectRoot\backend\.venv\Scripts\python.exe`" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

Start-Sleep -Seconds 2

# Start Frontend in a separate Command Prompt window
Start-Process cmd.exe -ArgumentList "/k", "cd /d `"$projectRoot\frontend`" && npm run dev -- --host 127.0.0.1"

Start-Sleep -Seconds 2

# Launch browser
Start-Process "http://localhost:5173"

Write-Host "App started! Backend at http://127.0.0.1:8000 and Frontend at http://localhost:5173" -ForegroundColor Green
