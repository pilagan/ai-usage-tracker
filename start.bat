@echo off
title AI Usage Tracker

echo.
echo  AI Usage Tracker
echo  ================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Python not found. Please install Python 3.11+
    pause
    exit /b 1
)

:: Install dependencies if needed
echo  Checking dependencies...
pip install -q -r "%~dp0requirements.txt"

echo.
echo  Starting monitor and dashboard as background processes...
powershell -Command "$d='%~dp0'.TrimEnd('\'); Start-Process python -ArgumentList 'monitor.py'   -WorkingDirectory $d -WindowStyle Minimized; Start-Process python -ArgumentList 'dashboard.py' -WorkingDirectory $d -WindowStyle Minimized"

echo.
echo  Both processes are running in the background.
echo  Open your browser at: http://127.0.0.1:5000
echo.
echo  To stop them, open Task Manager and end the python.exe processes.
echo.
pause
