#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = "--native" ]; then
    (cd frontend && npm ci --no-audit --no-fund && npm run build)
    python3 -m venv .venv
    .venv/bin/python -m pip install -r backend/requirements.txt
    cd backend
    exec ../.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
fi
if [ ! -f .env ]; then
    umask 077
    cp .env.example .env
fi
docker compose up --build -d --wait
docker compose port opspilot 8000
