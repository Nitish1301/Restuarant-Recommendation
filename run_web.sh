#!/usr/bin/env bash
set -euo pipefail

# Gemini credentials are loaded from the project .env file by python-dotenv.
# No interactive key prompt; the key is never written to browser code.
if [[ ! -f ".env" ]]; then
  echo "No .env file found. Create one from .env.example and add your Gemini API key."
fi

exec python -m uvicorn app.api.server:app --reload --host 127.0.0.1 --port 8000
