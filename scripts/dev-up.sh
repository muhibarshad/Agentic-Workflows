#!/usr/bin/env bash
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Start the full local stack for realtime testing:
#   Langfuse → Worker → RAG API → Vision → Frontend
#
# Usage (from repo root):
#   ./scripts/dev-up.sh
#   make dev-up
#
# Stop everything:
#   ./scripts/dev-down.sh
#   make dev-down
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PID_DIR="$ROOT/.dev-pids"
LOG_DIR="$ROOT/.dev-logs"
mkdir -p "$PID_DIR" "$LOG_DIR"

# Ports (worker = ARQ/Redis — NO HTTP port, so no clash with vision :8001)
LANGFUSE_PORT=3000
API_PORT=8000
VISION_PORT=8001
FRONTEND_PORT=3001

RED=$'\033[0;31m'
GREEN=$'\033[0;32m'
YELLOW=$'\033[1;33m'
CYAN=$'\033[0;36m'
NC=$'\033[0m'

info()  { echo "${CYAN}→${NC} $*"; }
ok()    { echo "${GREEN}✓${NC} $*"; }
warn()  { echo "${YELLOW}!${NC} $*"; }
fail()  { echo "${RED}✗${NC} $*"; exit 1; }

port_in_use() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -ltn "sport = :$port" 2>/dev/null | grep -q ":$port"
  else
    lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1
  fi
}

wait_http() {
  local url="$1"
  local name="$2"
  local tries="${3:-60}"
  local i code
  for ((i = 1; i <= tries; i++)); do
    # --max-time is critical: without it curl can hang forever on a
    # half-open docker publish (looks like the script is "stuck").
    code="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 2 --max-time 3 "$url" 2>/dev/null || true)"
    if [[ "$code" =~ ^[23][0-9][0-9]$ ]]; then
      ok "$name is up ($url) [$code]"
      return 0
    fi
    if (( i % 5 == 0 )); then
      info "Waiting for $name... (${i}/${tries}, last_http=${code:-timeout})"
    fi
    sleep 1
  done
  fail "$name did not become ready: $url"
}

start_bg() {
  local name="$1"
  local logfile="$LOG_DIR/$name.log"
  local pidfile="$PID_DIR/$name.pid"
  shift

  if [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
    warn "$name already running (pid $(cat "$pidfile")) — skipping"
    return 0
  fi

  info "Starting $name..."
  nohup "$@" >"$logfile" 2>&1 &
  echo $! >"$pidfile"
  ok "$name started (pid $!, log: $logfile)"
}

echo ""
echo "━━━ RAG Docs Platform — full local stack ━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Langfuse  :$LANGFUSE_PORT"
echo "  RAG API   :$API_PORT"
echo "  Vision    :$VISION_PORT"
echo "  Frontend  :$FRONTEND_PORT"
echo "  Worker    ARQ (Redis) — no HTTP port (no conflict with vision)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── 0. Preconditions ──────────────────────────────────────────────────
[[ -x "$ROOT/.venv/bin/uvicorn" ]] || fail "Root .venv missing — run: uv sync"
[[ -d "$ROOT/vision-service/.venv" || -x "$ROOT/vision-service/.venv/bin/uvicorn" ]] \
  || warn "vision-service .venv may be missing — will use: cd vision-service && uv run ..."
command -v docker >/dev/null || fail "docker is required for Langfuse"
command -v pnpm >/dev/null || fail "pnpm is required for frontend"
command -v curl >/dev/null || fail "curl is required for health checks"

# Hard port clashes (before we start anything)
if port_in_use "$VISION_PORT"; then
  warn "Port $VISION_PORT already in use — vision may fail to bind. Check: lsof -i :$VISION_PORT"
fi
if port_in_use "$API_PORT"; then
  warn "Port $API_PORT already in use — API may fail to bind. Check: lsof -i :$API_PORT"
fi
if port_in_use "$FRONTEND_PORT"; then
  warn "Port $FRONTEND_PORT already in use — frontend may fail to bind."
fi

# ── 1. Langfuse first (so traces work as soon as APIs boot) ────────────
info "1/5 Langfuse observability stack"
docker compose --profile observability up -d
# Prefer the public health endpoint (root UI may redirect / auth).
wait_http "http://127.0.0.1:$LANGFUSE_PORT/api/public/health" "Langfuse" 90

# ── 2. Migrations (safe; needed for API/worker) ───────────────────────
info "2/5 Alembic migrate"
"$ROOT/.venv/bin/alembic" upgrade head
ok "Migrations at HEAD"

# ── 3. ARQ worker (no HTTP port — listens on Redis only) ──────────────
info "3/5 ARQ worker"
start_bg worker "$ROOT/.venv/bin/arq" app.worker.tasks.WorkerSettings
sleep 1

# ── 4. RAG API (:8000) ────────────────────────────────────────────────
info "4/5 RAG API"
start_bg api "$ROOT/.venv/bin/uvicorn" app.main:app \
  --reload --host 127.0.0.1 --port "$API_PORT"
wait_http "http://127.0.0.1:$API_PORT/docs" "RAG API" 45

# ── 5. Vision service (:8001) ─────────────────────────────────────────
info "5/5 Vision service"
start_bg vision bash -lc \
  "cd \"$ROOT/vision-service\" && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port $VISION_PORT"
wait_http "http://127.0.0.1:$VISION_PORT/health" "Vision" 45

# ── 6. Frontend (:3001) ───────────────────────────────────────────────
info "6/6 Frontend (Next.js)"
if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  warn "frontend/node_modules missing — running pnpm install"
  (cd "$ROOT/frontend" && pnpm install)
fi
start_bg frontend bash -lc "cd \"$ROOT/frontend\" && pnpm dev"
wait_http "http://localhost:$FRONTEND_PORT" "Frontend" 90

echo ""
echo "━━━ ✅ All services running ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Frontend     http://localhost:$FRONTEND_PORT"
echo "  Live vision  http://localhost:$FRONTEND_PORT/vision/live"
echo "  RAG API      http://127.0.0.1:$API_PORT/docs"
echo "  Vision API   http://127.0.0.1:$VISION_PORT/docs"
echo "  Langfuse     http://localhost:$LANGFUSE_PORT"
echo "  Worker       ARQ background (Redis) — no port clash with vision"
echo ""
echo "  Logs:  $LOG_DIR/"
echo "  Stop:  ./scripts/dev-down.sh   (or: make dev-down)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
