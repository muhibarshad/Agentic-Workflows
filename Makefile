# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# RAG Docs Platform — Makefile
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

.PHONY: run worker db-up test postman-sync help

help:
	@echo "RAG Docs Platform Development Commands:"
	@echo "  make run          - Start the FastAPI dev server (port 8000)"
	@echo "  make worker       - Start the background ARQ worker"
	@echo "  make db-up        - Start Postgres and Redis in docker-compose"
	@echo "  make test         - Run database tests and integration suite"
	@echo "  make postman-sync - Synchronize OpenAPI spec to Postman Collection"

run:
	.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

worker:
	.venv/bin/arq app.worker.tasks.WorkerSettings

db-up:
	docker compose up -d db redis

test:
	.venv/bin/pytest

postman-sync:
	.venv/bin/python api-testing/sync_postman.py
