#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
fi

cleanup() {
  if [ -n "${BACK_PID:-}" ]; then kill "$BACK_PID" 2>/dev/null || true; fi
  if [ -n "${FRONT_PID:-}" ]; then kill "$FRONT_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

echo "Starting Panchnama backend on http://127.0.0.1:8000 ..."
"$PYTHON_BIN" -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --reload &
BACK_PID=$!

echo "Starting Panchnama frontend on http://127.0.0.1:5173 ..."
(cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) &
FRONT_PID=$!

wait "$BACK_PID" "$FRONT_PID"
