@echo off
cd /d "%~dp0\.."
if not exist .env copy .env.example .env
cd backend
python -m venv .venv
call .venv\Scripts\activate
pip install -e ".[dev]"
python -m playwright install chromium
cd ..\frontend
call npm install
echo Done. Start Postgres (docker compose up -d db), then see README for run commands.
