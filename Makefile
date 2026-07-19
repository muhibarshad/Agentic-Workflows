# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# RAG Docs Platform — Makefile
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

.PHONY: run worker db-up test lint format postman-sync check help

help:
	@echo ""
	@echo "RAG Docs Platform — Development Commands"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@echo "  make run          - Full pipeline: format → lint → test → sync → server + worker"
	@echo "  make server       - Start only the FastAPI dev server (port 8000)"
	@echo "  make worker       - Start only the background ARQ worker"
	@echo "  make db-up        - Start Postgres and Redis via docker-compose"
	@echo "  make test         - Run pytest with coverage report"
	@echo "  make lint         - Run ruff check with auto-fix"
	@echo "  make format       - Run black code formatter"
	@echo "  make check        - Format + lint + test (no server)"
	@echo "  make postman-sync - Sync OpenAPI spec → Postman collection"
	@echo ""

# ── Individual commands ───────────────────────────────────────────────

format:
	@echo "━━━ 🎨 Formatting with Black ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/black app/ tests/

lint:
	@echo "━━━ 🔍 Linting with Ruff ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/ruff check . --fix

test:
	@echo "━━━ 🧪 Running Tests ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/pytest tests/ --cov=app --cov-report=term-missing

postman-sync:
	@echo "━━━ 📮 Syncing Postman Collection ━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/python api-testing/sync_postman.py

server:
	.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

worker:
	.venv/bin/arq app.worker.tasks.WorkerSettings

db-up:
	docker compose up -d db redis

# ── Combined commands ─────────────────────────────────────────────────

# Format + Lint + Test (CI-friendly, no server)
check: format lint test
	@echo ""
	@echo "━━━ ✅ All checks passed ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Full pipeline: format → lint → test → postman sync → start server + worker
run: format lint test postman-sync
	@echo ""
	@echo "━━━ 🚀 Starting API server + Worker ━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "    API:    http://127.0.0.1:8000"
	@echo "    Docs:   http://127.0.0.1:8000/docs"
	@echo "    Worker: arq background process"
	@echo ""
	@# Start worker in background, server in foreground
	@# When you Ctrl+C the server, the worker also stops (trap)
	.venv/bin/arq app.worker.tasks.WorkerSettings & \
	ARQ_PID=$$!; \
	trap "kill $$ARQ_PID 2>/dev/null" EXIT; \
	.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
