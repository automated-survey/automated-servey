#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env
(cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && python -m playwright install chromium)
(cd frontend && npm install)
echo "Done. Start Postgres (docker compose up -d db), then see README for run commands."
