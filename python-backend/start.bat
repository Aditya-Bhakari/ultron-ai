@echo off
REM PROJECT ULTRON — Beginner-friendly Windows launcher
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ULTRON] Creating lightweight Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Python 3.10+ not found. Please install Python and check "Add to PATH".
        pause
        exit /b 1
    )
    echo [ULTRON] Installing lightweight dependencies...
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\pip.exe install -r requirements.txt
)

if not exist ".env" (
    copy .env.example .env >nul
    echo [ULTRON] Created .env from .env.example (Offline Core active until you add GEMINI_API_KEY).
)

echo [ULTRON] Launching server at http://localhost:8000 ...
start "" http://localhost:8000
.venv\Scripts\python.exe run.py
pause
