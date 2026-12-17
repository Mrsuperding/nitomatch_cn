#!/usr/bin/env bash
# Development mode: API on port 8000, Vite dev server on http://localhost:5173 (hot reload).
# Use start.sh to open the app from an iPhone.
set -euo pipefail
cd "$(dirname "$0")"
(cd backend && exec .venv/bin/python -m uvicorn nitomatch.core.api:app --port 8000) &
API=$!
trap 'kill $API 2>/dev/null || true' EXIT INT TERM
echo "NitoMatch (development): http://localhost:5173"
cd frontend && npm run dev
