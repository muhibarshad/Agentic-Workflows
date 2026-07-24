# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# RAG Docs Platform — Makefile
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

.PHONY: run worker db-up test lint format postman-sync check help observability-up observability-down \
        migrate-generate migrate-upgrade migrate-downgrade migrate-history migrate-reset

# Custom message for migration generate (override with: make migrate-generate MSG="add new field")
MSG ?= auto_migration

help:
	@echo ""
	@echo "RAG Docs Platform — Development Commands"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@echo "  make run                    - Full pipeline: format → lint → test → DB infra → migrate gen+head → postman sync → server + worker"
	@echo "  make server                 - Start infrastructure + FastAPI dev server (port 8000)"
	@echo "  make worker                 - Start only the background ARQ worker"
	@echo "  make db-up                  - Start Postgres + Redis + Observability via docker-compose"
	@echo "  make observability-up       - Start only Langfuse observability stack"
	@echo "  make observability-down     - Stop Langfuse observability stack"
	@echo ""
	@echo "  📀 Database Migration Commands"
	@echo "  ───────────────────────────────"
	@echo "  make migrate-generate       - Alembic: detect model changes → generate new migration file"
	@echo "                                (Override message: make migrate-generate MSG=\"add users table\")"
	@echo "  make migrate-upgrade        - Alembic: upgrade database to LATEST migration (head)"
	@echo "  make migrate-downgrade      - Alembic: rollback LAST migration (1 step down)"
	@echo "  make migrate-history        - Alembic: show migration history / current version"
	@echo "  make migrate-reset          - ⚠️  Alembic: rollback ALL migrations (fresh start)"
	@echo ""
	@echo "  make test                   - Run pytest with coverage report"
	@echo "  make lint                   - Run ruff check with auto-fix"
	@echo "  make format                 - Run black code formatter"
	@echo "  make check                  - Format + lint + test (no server)"
	@echo "  make postman-sync           - Sync OpenAPI spec → Postman collection"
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

# ── Database Migration Commands (Alembic) ──────────────────────────────

migrate-generate: db-up
	@echo "━━━ 📀 Generating Alembic Migration ━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "    Message: \"$(MSG)\""
	@echo ""
	@# Wait 1s to ensure Postgres is up (if it was just started via db-up)
	@sleep 1
	.venv/bin/alembic revision --autogenerate -m "$(MSG)"

migrate-upgrade: db-up
	@echo "━━━ ⬆️  Applying Migrations (upgrade to head) ━━━━━━━━━━━━━━━━━"
	@echo ""
	@sleep 1
	.venv/bin/alembic upgrade head

migrate-downgrade:
	@echo "━━━ ⬇️  Rolling Back LAST Migration (downgrade -1) ━━━━━━━━━━━"
	@echo ""
	.venv/bin/alembic downgrade -1

migrate-history:
	@echo "━━━ 📜 Migration History ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	.venv/bin/alembic history --verbose

migrate-reset:
	@echo "━━━ ⚠️  RESETTING Database (downgrade base) ━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@echo -n "    Are you sure? This will ERASE ALL schema data! [y/N] " && read ans && [ $${ans:-N} = y ]
	@echo ""
	.venv/bin/alembic downgrade base

postman-sync:
	@echo "━━━ 📮 Syncing Postman Collection ━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/python api-testing/sync_postman.py

observability-up:
	@echo "━━━ 🔬 Starting Observability Stack (Langfuse) ━━━━━━━━━━━━━━"
	@echo "    Langfuse UI: http://localhost:3000"
	@echo "    (Login with default credentials from docker-compose.yml)"
	@echo ""
	docker compose --profile observability up -d

observability-down:
	@echo "━━━ 🛑 Stopping Observability Stack (Langfuse) ━━━━━━━━━━━━━━"
	docker compose --profile observability down

server: observability-up migrate-upgrade
	@echo "━━━ 🚀 Starting FastAPI Dev Server ━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "    API:    http://127.0.0.1:8000"
	@echo "    Docs:   http://127.0.0.1:8000/docs"
	@echo ""
	.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

worker:
	.venv/bin/arq app.worker.tasks.WorkerSettings

db-up: observability-up
	@echo "━━━ 🗄️  Starting Postgres + Redis ━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	docker compose up -d db redis

# ── Combined commands ─────────────────────────────────────────────────

# Format + Lint + Test (CI-friendly, no server)
check: format lint test
	@echo ""
	@echo "━━━ ✅ All checks passed ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Full pipeline:
#   1. Code Quality (format → lint → test)
#   2. Infrastructure (db-up: observability + postgres + redis)
#   3. Database (migrate-generate → migrate-upgrade HEAD)
#   4. API Sync (postman-sync)
#   5. Run App (server + worker)
run: format lint test db-up migrate-generate migrate-upgrade postman-sync
	@echo ""
	@echo "━━━ 🚀 Starting API server + Worker ━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "    API:       http://127.0.0.1:8000"
	@echo "    Docs:      http://127.0.0.1:8000/docs"
	@echo "    Langfuse:  http://localhost:3000"
	@echo "    Worker:    arq background process"
	@echo ""
	@# Start worker in background, server in foreground
	@# When you Ctrl+C the server, the worker also stops (trap)
	.venv/bin/arq app.worker.tasks.WorkerSettings & \
	ARQ_PID=$$!; \
	trap "kill $$ARQ_PID 2>/dev/null" EXIT; \
	.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
