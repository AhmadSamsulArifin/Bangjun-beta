#!/usr/bin/env sh
set -e

export PYTHONPATH="/app:${PYTHONPATH}"
export PORT="${PORT:-7860}"

# Jika GOOGLE_API_KEY dan PGHOST tersedia, jalankan server MCP Toolbox di background
if [ -n "${GOOGLE_API_KEY}" ]; then
  echo "[Entrypoint] Menjalankan googleapis/mcp-toolbox pada 127.0.0.1:5000..."
  toolbox --config /app/rag_service/mcp/tools.yaml --address 127.0.0.1 --port 5000 &
  sleep 2
fi

echo "[Entrypoint] Menjalankan FastAPI Bangjun Bot pada 0.0.0.0:${PORT}..."
exec uvicorn rag_service.app.main:app --host 0.0.0.0 --port "${PORT}"
