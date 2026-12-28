#!/usr/bin/env bash
# PROJECT ULTRON — Linux / macOS launcher
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[ULTRON] Creating lightweight Python virtual environment..."
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
fi

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "[ULTRON] Created .env from .env.example (Offline Core active until you add GEMINI_API_KEY)."
fi

echo "[ULTRON] Launching server at http://localhost:8000 ..."
exec .venv/bin/python run.py
