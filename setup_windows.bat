@echo off
setlocal
cd /d "%~dp0"
echo ======================================================
echo Asklytics AI - Windows dependency setup
echo ======================================================
set "PYCMD="
where py >nul 2>nul
if %errorlevel% equ 0 (
  set "PYCMD=py -3.11"
) else (
  where python >nul 2>nul
  if %errorlevel% equ 0 (
    set "PYCMD=python"
  )
)
if "%PYCMD%"=="" (
  echo ERROR: Python not found. Install Python 3.11 and select Add Python to PATH.
  pause
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo ERROR: npm not found. Install Node.js 20 LTS or newer, then reopen this window.
  pause
  exit /b 1
)
if not exist "backend\.venv\Scripts\python.exe" (
  echo Creating backend virtual environment...
  %PYCMD% -m venv backend\.venv
  if errorlevel 1 (
    echo Retrying with system python...
    python -m venv backend\.venv
    if errorlevel 1 (
      echo Python 3.11 was not found. Install Python 3.11, or create the venv with your installed Python manually.
      pause
      exit /b 1
    )
  )
)
echo Installing backend packages...
call "backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
call "backend\.venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 (echo Backend dependency installation failed.& pause & exit /b 1)
echo Installing frontend packages...
cd frontend
call npm install
if errorlevel 1 (echo Frontend dependency installation failed.& cd .. & pause & exit /b 1)
cd ..
echo.
echo Setup complete. Run start_windows.bat to launch the app.
pause
