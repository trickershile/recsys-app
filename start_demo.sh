#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "=== Shopify AI Storefront - Arranque Demo ==="

if [ ! -x ".venv/bin/python" ]; then
  echo "[1/5] Creando entorno virtual .venv..."
  python3 -m venv .venv
fi

PY="./.venv/bin/python"

if ! "$PY" -c "import fastapi, uvicorn, streamlit, torch, pika, pandas, requests" 2>/dev/null; then
  echo "[2/5] Instalando dependencias de requirements.txt..."
  "$PY" -m pip install --upgrade pip
  "$PY" -m pip install -r requirements.txt
else
  echo "[2/5] Dependencias Python OK."
fi

if command -v docker >/dev/null 2>&1; then
  echo "[3/5] Levantando broker RabbitMQ con Docker..."
  docker compose up -d rabbitmq
  sleep 3
else
  echo "[3/5] Docker no detectado: asumiendo RabbitMQ local en 127.0.0.1:5672."
fi

export API_URL="http://127.0.0.1:8014"
export RABBITMQ_HOST="127.0.0.1"
export RABBITMQ_PORT="5672"
export MODEL_PATH="$(pwd)/model/model.pth"
export WORKER_STATS_PATH="/tmp/recsys_worker_stats.json"

cleanup() {
  echo ""
  echo "Deteniendo API y Workers..."
  kill "${API_PID:-}" "${W1_PID:-}" "${W2_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[4/5] Iniciando API (:8014) y Workers..."
"$PY" -m uvicorn api:app --host 127.0.0.1 --port 8014 --workers 2 --no-access-log &
API_PID=$!
"$PY" worker.py &
W1_PID=$!
"$PY" worker.py &
W2_PID=$!

sleep 3

echo ""
echo "=== Servicios listos ==="
echo "  Tienda Streamlit : http://localhost:8501"
echo "  API / Swagger    : http://127.0.0.1:8014/docs"
echo "  Verify Hybrid    : http://127.0.0.1:8014/verify/hybrid"
echo "  RabbitMQ Panel   : http://localhost:15672 (guest / guest)"
echo ""

"$PY" -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false
