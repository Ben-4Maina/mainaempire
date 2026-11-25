@echo off
title Maina Empire Unified Control Center
cd /d "%~dp0"
set "PY=py"
where py >nul 2>&1
if errorlevel 1 set "PY=python"
%PY% --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.11+ is required. Install from https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
echo Starting Maina Empire...
start "" http://127.0.0.1:5000/setup
python app.py
pause
