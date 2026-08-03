# 🚀 RAG Docs Platform - Development Commands

A complete cheat sheet of all commands used while building the project.

---


# 🐍 Python Virtual Environment (uv)

## Create Virtual Environment

```bash
uv venv
```

## Activate (Linux/macOS)

```bash
source .venv/bin/activate
```
s
## Deactivate

```bash
deactivate
```

---

# 📦 Package Management (uv)

## Install Package

```bash
uv add fastapi
```

## Install Multiple Packages

```bash
uv add fastapi uvicorn sqlalchemy asyncpg alembic pydantic-settings
```

## Install Development Dependencies

```bash
uv add --dev pytest black ruff
```

## Install Optional Extras

### Email Validation

```bash
uv add "pydantic[email]"
```

### Argon2 Password Hashing

```bash
uv add "pwdlib[argon2]"
```

### Crawl4AI

```bash
uv add crawl4ai
```

### Playwright

```bash
uv add playwright
```

---

## Remove Package

```bash
uv remove package_name
```

## Install Dependencies From Lock File

```bash
uv sync
```

---

## Update All Packages

```bash
uv lock --upgrade
```

---

## Upgrade Specific Package

```bash
uv add fastapi@latest
```

---

## Show Installed Packages

```bash
uv pip list
```

---

## Freeze Installed Packages

```bash
uv pip freeze
```

---

# 🌐 Run FastAPI

## Development Server

```bash
uvicorn app.main:app --reload
```

## Specify Port

```bash
uvicorn app.main:app --reload --port 8000
```

> Vision service alag process hai (`:8001`). ARQ worker HTTP port use nahi karta —
> Redis queue consumer hai, isliye vision `:8001` se conflict nahi hota.

## Specify Host

```bash
uvicorn app.main:app --reload --host 0.0.0.0
```

---

# 📖 API Documentation

Swagger UI

```
http://127.0.0.1:8000/docs
```

ReDoc

```
http://127.0.0.1:8000/redoc
```

OpenAPI Schema

```
http://127.0.0.1:8000/openapi.json
```

---

# 🐘 PostgreSQL

## Connect to PostgreSQL

```bash
psql -U postgres
```

## List Databases

```sql
\l
```

## Connect to Database

```sql
\c rag_docs_db
```

## Show Tables

```sql
\dt
```

## Describe Table

```sql
\d users
```

## Exit PostgreSQL

```sql
\q
```

---

# 🗃️ Alembic Migrations

## Initialize Alembic

```bash
alembic init alembic
```

---

## Generate Migration

```bash
alembic revision --autogenerate -m "initial tables"
```

---

## Apply Latest Migration

```bash
alembic upgrade head
```

---

## Upgrade One Revision

```bash
alembic upgrade +1
```

---

## Downgrade One Revision

```bash
alembic downgrade -1
```

---

## Downgrade to Base

```bash
alembic downgrade base
```

---

## Show Migration History

```bash
alembic history
```

---

## Show Current Revision

```bash
alembic current
```

---

## Show Heads

```bash
alembic heads
```

---

## Show Branches

```bash
alembic branches
```

---

## Create Empty Migration

```bash
alembic revision -m "message"
```

---

## Stamp Database (Without Running Migration)

```bash
alembic stamp head
```

---

# 🎭 Playwright

## Install Browser Binaries

```bash
playwright install
```

or

```bash
python -m playwright install
```

---

## Install Chromium Only

```bash
playwright install chromium
```

---

## Install Firefox Only

```bash
playwright install firefox
```

---

## Install WebKit Only

```bash
playwright install webkit
```

---

# 🧪 Testing

## Run All Tests

```bash
pytest
```

## Verbose Output

```bash
pytest -v
```

---

# 🎨 Code Formatting

## Black

```bash
black .
```

---

## Ruff Lint

```bash
ruff check .
```

---

## Ruff Auto Fix

```bash
ruff check . --fix
```

---

# 🐳 Docker

## Build Image

```bash
docker compose build
```

## Start Containers

```bash
docker compose up
```

---

## Start in Background

```bash
docker compose up -d
```

---

## Stop Containers

```bash
docker compose down
```

---

## View Logs

```bash
docker compose logs
```

---

## Follow Logs

```bash
docker compose logs -f
```

---

# 📝 Git

## Initialize Repository

```bash
git init
```

## Check Status

```bash
git status
```

## Add Files

```bash
git add .
```

## Commit

```bash
git commit -m "Initial commit"
```

## View Log

```bash
git log --oneline
```

## Create Branch

```bash
git checkout -b feature-name
```

## Switch Branch

```bash
git checkout main
```

## Pull

```bash
git pull
```

## Push

```bash
git push origin main
```

---

# 🔍 Useful Commands

## Find Python Version

```bash
python --version
```

## Find uv Version

```bash
uv --version
```

## Find Alembic Version

```bash
alembic --version
```

## Find FastAPI/Uvicorn Version

```bash
uvicorn --version
```

## Show Installed Packages

```bash
uv pip list
```

## Show Package Details

```bash
uv pip show package_name
```

Example:

```bash
uv pip show sqlalchemy
```

---

# 🧹 Clean Python Cache

```bash
find . -type d -name "__pycache__" -exec rm -rf {} +
```

Remove `.pyc` files:

```bash
find . -name "*.pyc" -delete
```

---

# 📂 Project Tree

```bash
tree
```

If not installed:

```bash
sudo apt install tree
```

---

# 📌 Most Frequently Used Commands

```bash
# Activate venv
source .venv/bin/activate

# Install packages
uv add package_name

# Sync dependencies
uv sync

# Run FastAPI
uvicorn app.main:app --reload

# Generate migration
alembic revision --autogenerate -m "message"

# Apply migration
alembic upgrade head

# Install Playwright browsers
playwright install

# Run tests
pytest

# Format code
black .

# Lint
ruff check . --fix

# Docker
docker compose up -d
```

uv add --dev pytest pytest-asyncio httpx aiosqlite

# Sab tests chalao
uv run pytest tests/ -v

# Specific file
uv run pytest tests/test_auth.py -v

# Coverage ke saath (optional)
uv add --dev pytest-cov
uv run pytest tests/ --cov=app --cov-report=term-missing

# Terminal 1 — FastAPI (RAG API)
uv run uvicorn app.main:app --reload --port 8000

# Terminal 2 — ARQ worker (NO HTTP port — Redis only; safe with vision :8001)
uv run arq app.worker.tasks.WorkerSettings

# Terminal 3 — Vision
cd vision-service && uv run uvicorn app.main:app --reload --port 8001

# OR everything at once:
make dev-up      # Langfuse + worker + API + vision + frontend
make dev-down    # stop all

# Sirf infrastructure (development daily use)
docker compose up

# Infrastructure + Langfuse (jab observability setup karna ho)
docker compose --profile observability up

# Infrastructure + API + Worker (jab poori app test karni ho)
docker compose --profile app up

# Sab kuch ek saath (production-like test)
docker compose --profile app --profile observability up

ALTER USER muhib WITH PASSWORD 'pppppp';
psql -h 127.0.0.1 -p 5434 -U muhib -d postgres