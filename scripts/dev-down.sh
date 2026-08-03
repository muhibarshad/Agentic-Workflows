#!/usr/bin/env bash
# Stop everything started by scripts/dev-up.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="$ROOT/.dev-pids"

CYAN=$'\033[0;36m'
GREEN=$'\033[0;32m'
YELLOW=$'\033[1;33m'
NC=$'\033[0m'

info() { echo "${CYAN}→${NC} $*"; }
ok()   { echo "${GREEN}✓${NC} $*"; }
warn() { echo "${YELLOW}!${NC} $*"; }

stop_one() {
  local name="$1"
  local pidfile="$PID_DIR/$name.pid"
  if [[ ! -f "$pidfile" ]]; then
    return 0
  fi
  local pid
  pid="$(cat "$pidfile")"
  if kill -0 "$pid" 2>/dev/null; then
    info "Stopping $name (pid $pid)..."
    # Kill process group if possible (covers uv/pnpm children)
    kill "$pid" 2>/dev/null || true
    sleep 1
    if kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
    fi
    # Also stop common child listeners started under nohup wrappers
    pkill -P "$pid" 2>/dev/null || true
    ok "$name stopped"
  else
    warn "$name pid file stale — removing"
  fi
  rm -f "$pidfile"
}

echo ""
echo "━━━ Stopping local stack ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

stop_one frontend
stop_one vision
stop_one api
stop_one worker

# Extra safety: known ports if orphaned children remain
for port in 3001 8000 8001; do
  if command -v lsof >/dev/null 2>&1; then
    pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "${pids:-}" ]]; then
      warn "Port :$port still held by: $pids — killing"
      # shellcheck disable=SC2086
      kill $pids 2>/dev/null || true
      sleep 0.5
      # shellcheck disable=SC2086
      kill -9 $pids 2>/dev/null || true
    fi
  fi
done

info "Stopping Langfuse docker profile..."
(cd "$ROOT" && docker compose --profile observability down) || warn "Langfuse docker down failed (maybe already stopped)"
ok "Langfuse stopped"

echo ""
ok "Stack down."
echo ""
