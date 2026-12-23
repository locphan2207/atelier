#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi

if [[ ! -d "web/dist" ]]; then
  echo "Building Atelier Web Studio frontend..."
  (cd web && npm install && npm run build)
fi

PORT="${ATELIER_PORT:-8787}"
echo "Starting Atelier Web Studio on http://127.0.0.1:${PORT}"
exec .venv/bin/uvicorn server.app:app --host 127.0.0.1 --port "${PORT}"
