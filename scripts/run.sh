#!/bin/bash
# One-command start: creates the venv on first run, installs deps,
# runs the tests, then starts the server on http://127.0.0.1:8000
set -e
cd "$(dirname "$0")/../backend"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
.venv/bin/python -m pytest tests/ -q
.venv/bin/uvicorn app.main:app --reload --port 8000
