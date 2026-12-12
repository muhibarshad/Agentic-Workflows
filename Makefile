# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# RAG Docs Platform — Makefile
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

.PHONY: run worker db-up test lint format postman-sync check help observability-up observability-down \
        migrate-generate migrate-upgrade migrate-downgrade migrate-history migrate-reset \
        vision vision-test dev-up dev-down \
        seed eval mcp-stdio a2a-agent a2a-test test-fast

# Custom message for migration generate (override with: make migrate-generate MSG="add new field")
MSG ?= auto_migration

help:
	@echo ""
	@echo "RAG Docs Platform — Development Commands"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@echo "  NOTE: Uses SYSTEM Postgres (port 5434) + SYSTEM Redis (port 6379)"
	@echo "        (sudo systemctl start postgresql redis-server)"
	@echo ""
	@echo "  make run                    - Full pipeline: format → lint → test → migrate-upgrade → postman sync → observability → server + worker"
	@echo "  make server                 - Start Langfuse observability + migrate + FastAPI dev server (port 8000)"
	@echo "  make worker                 - Start only the background ARQ worker"
	@echo "  make vision                 - Start the Vision/VLM microservice (port 8001)"
	@echo "  make vision-test            - Run the vision-service test suite (mocked)"
	@echo "  make dev-up                 - Start ALL local services (Langfuse+worker+API+vision+frontend)"
	@echo "  make dev-down               - Stop everything started by make dev-up"
	@echo "  make db-up                  - (No-op) Uses system Postgres/Redis, not docker"
	@echo "  make observability-up       - Start only Langfuse observability stack (docker)"
	@echo "  make observability-down     - Stop Langfuse observability stack"
	@echo ""
	@echo "  📀 Database Migration Commands"
	@echo "  ───────────────────────────────"
	@echo "  make migrate-generate       - ⚠️  Alembic: detect MODEL CHANGES → generate NEW migration file"
	@echo "                                (Run ONLY when you CHANGE models in app/models/*.py!)"
	@echo "                                (Custom message: make migrate-generate MSG=\"add users table\")"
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
	@echo "  🤖 AetherOS (offline — no AI API needed)"
	@echo "  ───────────────────────────────"
	@echo "  make seed                   - Seed demo businesses (GlowSkincare, TechFix, OrganicBazaar)"
	@echo "  make eval                   - Run golden evaluation suites → evaluations/reports/latest.html"
	@echo "  make test-fast              - Run backend + external agent tests (no coverage)"
	@echo "  make mcp-stdio WS=<uuid>    - Run the Business Data MCP server over stdio"
	@echo "  make a2a-agent              - Start the external A2A marketing agent (port 8010)"
	@echo "  make a2a-test               - Run the external agent's tests"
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
# NOTE: Uses SYSTEM Postgres (port 5434 from .env), not docker!
#       sudo systemctl start postgresql redis-server

# SAFE Auto-Generate:
#   1. Runs alembic autogenerate
#   2. Checks if new file is EMPTY (has no actual migration operations)
#      Rules for "empty":
#        - Contains NO "op." commands (no create_table, add_column, drop_index etc.)
#   3. If EMPTY → DELETES the file automatically (no trash files!)
#   4. If REAL CHANGES → keeps file, prints confirmation
migrate-generate:
	@echo "━━━ 📀 Generating Alembic Migration (SAFE: empty = auto-delete) ━━━"
	@echo "    Message: \"$(MSG)\""
	@echo ""
	@BEFORE_COUNT=$$(ls alembic/versions/*.py 2>/dev/null | wc -l); \
	.venv/bin/alembic revision --autogenerate -m "$(MSG)"; \
	AFTER_COUNT=$$(ls alembic/versions/*.py 2>/dev/null | wc -l); \
	if [ $$AFTER_COUNT -gt $$BEFORE_COUNT ]; then \
		NEW_FILE=$$(ls -t alembic/versions/*.py | head -1); \
		if ! grep -q 'op\.' $$NEW_FILE; then \
			echo "    ℹ️  No actual model changes detected (no op. commands) — deleting empty migration."; \
			echo "       $$NEW_FILE removed."; \
			rm -f $$NEW_FILE; \
		else \
			echo "    ✅ NEW MIGRATION FILE SAVED: $$NEW_FILE"; \
			echo "       Review this file before applying in production!"; \
		fi; \
	else \
		echo "    ℹ️  No new migration file created."; \
	fi

migrate-upgrade:
	@echo "━━━ ⬆️  Applying Migrations (upgrade to head) ━━━━━━━━━━━━━━━━━"
	@echo ""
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

# ── Vision Service (standalone microservice, port 8001) ───────────────
vision:
	@echo "━━━ 👁️  Starting Vision Service ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "    API:    http://127.0.0.1:8001"
	@echo "    Docs:   http://127.0.0.1:8001/docs"
	@echo ""
	cd vision-service && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8001

vision-test:
	@echo "━━━ 🧪 Vision Service tests (mocked — no network/GPU) ━━━━━━"
	cd vision-service && uv run pytest -q

# ── Full local stack (realtime testing) ───────────────────────────────
# Worker is ARQ/Redis — it does NOT bind :8001, so no conflict with vision.
dev-up:
	@chmod +x scripts/dev-up.sh scripts/dev-down.sh
	./scripts/dev-up.sh

dev-down:
	@chmod +x scripts/dev-down.sh
	./scripts/dev-down.sh

# NOTE: System Postgres/Redis, not docker!
db-up:
	@echo "━━━ 🗄️  System Postgres + Redis (no docker!) ━━━━━━━━━━━━━━━━━"
	@echo "    Make sure these are running:"
	@echo "      sudo systemctl start postgresql redis-server"
	@echo "      sudo systemctl status postgresql redis-server"
	@echo ""

# ── Combined commands ─────────────────────────────────────────────────

# Format + Lint + Test (CI-friendly, no server)
check: format lint test
	@echo ""
	@echo "━━━ ✅ All checks passed ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Full pipeline:
#   1. Code Quality (format → lint → test)
#   2. Database (SAFE migrate-generate: creates only if REAL model changes exist, empty = auto-deleted
#                 → migrate-upgrade HEAD — applies any pending migrations)
#   3. API Sync (postman-sync)
#   4. Observability (Langfuse via docker)
#   5. Run App (server + worker)
run: format lint test migrate-generate migrate-upgrade postman-sync observability-up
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

# ── AetherOS ──────────────────────────────────────────────────────────

seed:
	@echo "━━━ 🌱 Seeding demo businesses ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/python -m scripts.seed_business

eval:
	@echo "━━━ 📊 Running evaluation suites ━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	.venv/bin/python -m app.evaluations.runner

test-fast:
	.venv/bin/pytest -q tests services/external-marketing-agent/tests

mcp-stdio:
	@test -n "$(WS)" || (echo "usage: make mcp-stdio WS=<workspace-uuid>"; exit 1)
	MCP_WORKSPACE_ID=$(WS) .venv/bin/python -m app.mcp.business_data.server

a2a-agent:
	cd services/external-marketing-agent && ../../.venv/bin/uvicorn marketing_agent.main:app --port 8010 --reload

a2a-test:
	.venv/bin/pytest -q services/external-marketing-agent/tests
