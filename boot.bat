@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python 3.11 environment...
    py -3.11 -m venv .venv
    if errorlevel 1 (
        echo Could not create the environment. Install Python 3.11 and try again.
        exit /b 1
    )
)

echo Installing website dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed.
    exit /b 1
)

if not exist ".env" (
    copy /Y ".env.example" ".env" >nul
    if errorlevel 1 exit /b 1
)

echo Starting MindMatrix SignBridge website...
".venv\Scripts\python.exe" main.py
exit /b %errorlevel%
