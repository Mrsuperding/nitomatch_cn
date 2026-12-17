#!/usr/bin/env bash
# Analyse a video from the command line, without the web interface.
#
#   ./analyse.sh                    asks for everything
#   ./analyse.sh ~/videos/match.mp4 asks for the rest
#   ./analyse.sh --help             every option
#
# Run ./setup.sh once before.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
py="$root/backend/.venv/bin/python"
[ -x "$py" ] || { echo "NitoMatch is not installed yet: run ./setup.sh first." >&2; exit 1; }
# the engine is found through PYTHONPATH so that the paths you type stay relative to the
# folder you are in
PYTHONPATH="$root/backend" exec "$py" -m nitomatch.cli "$@"
