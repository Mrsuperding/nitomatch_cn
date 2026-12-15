#!/usr/bin/env bash
# NitoMatch on Linux / macOS: build the web interface if needed, then serve the app and the
# API on port 8000 for this computer and for an iPhone on the same Wi-Fi / hotspot.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f frontend/dist/index.html ]; then
  echo "Building the web interface..."
  (cd frontend && npm run build)
fi

echo "NitoMatch: http://localhost:8000 (open the address shown in Settings on the iPhone)"
cd backend
exec .venv/bin/python -m uvicorn nitobad.api:app --host 0.0.0.0 --port 8000
