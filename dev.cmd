@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.11 -m venv .venv
  if errorlevel 1 exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements-web.txt
if errorlevel 1 exit /b 1
if not exist .env (
  copy /Y .env.example .env >nul
)
.venv\Scripts\python.exe -m backend.web --reload
