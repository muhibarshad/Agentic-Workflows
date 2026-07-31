# 🤖 RAG Docs Platform — Intelligent Documentation Q&A

A **production-ready** Retrieval-Augmented Generation (RAG) platform for documentation Q&amp;A. Built with **FastAPI**, **LlamaIndex**, **Crawl4AI**, **PostgreSQL + pgvector**, and **ARQ background workers**.

---

## 🎯 Features

- **🕷️ Automated Web Crawling** — Register websites and auto-crawl documentation using Crawl4AI
- **🔍 Hybrid Search** — Semantic (pgvector) + Keyword (FTS) search with Reciprocal Rank Fusion (RRF)
- **💬 RAG Chat** — Context-aware Q&amp;A that retrieves relevant documentation chunks
- **🔐 Authentication** — Secure signup/login with JWT tokens
- **👥 Multi-User Isolation** — Each user manages their own websites and conversations
- **⚡ Background Jobs** — ARQ-powered async task queue for crawling/ingestion
- **📊 Content Deduplication** — Automatic handling of duplicate content across crawls
- **🧪 Comprehensive Tests** — 28 async tests with 67% coverage
- **🐳 Containerized** — Docker setup included for easy deployment
- **📮 Auto Postman Sync** — Generate Postman collection directly from OpenAPI spec (no server required)
- **👁️ Vision Microservice** — Standalone image describe / analyze / detect service (OpenAI + NVIDIA LocateAnything)
- **🎨 Code Quality** — Preconfigured with Black, Ruff, and MyPy

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| **API Framework** | FastAPI 0.116+ |
| **Background Tasks** | ARQ (Async Redis Queue) |
| **ORM** | SQLAlchemy 2.0+ (async) |
| **Database** | PostgreSQL 15+ with pgvector |
| **Web Crawling** | Crawl4AI |
| **RAG Pipeline** | LlamaIndex |
| **Embeddings** | OpenAI (configurable) |
| **Vision / VLM** | OpenAI GPT-4o + NVIDIA LocateAnything (HF Space / local) |
| **Testing** | pytest + pytest-asyncio + pytest-cov |
| **Code Quality** | ruff, black, mypy |
| **API Testing** | Postman (auto-synced collection) |
| **Dependency Management** | uv |

---

## 📋 Prerequisites

- **Python** 3.13+
- **PostgreSQL** 15+ with pgvector extension
- **Redis** 7+ (for ARQ background tasks)
- **OpenAI API Key** (for embeddings + LLM)
- **uv** package manager (or pip)

---

## 🚀 Quick Start

### 1. Clone &amp; Setup

```bash
git clone <repo-url>
cd rag-docs-platform

# Create virtual environment (if not using uv)
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
uv sync
# Or: pip install -e .
```

### 2. Environment Setup

Create `.env` file in project root (copy from `.env.example`):

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/rag_docs

# Redis
REDIS_URL=redis://localhost:6379/0

# LLM / Embeddings
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small

# JWT Secret
SECRET_KEY=your-super-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### 3. Database &amp; Services Setup

```bash
# Start PostgreSQL and Redis using Docker Compose
make db-up

# Apply database migrations
alembic upgrade head
```

### 4. Run Application (Full Stack)

```bash
# Runs format → lint → test → postman-sync → server + worker in one command!
make run
```

### 5. Other Useful Make Commands

| Command | Description |
|---------|-------------|
| `make help` | Show all available commands |
| `make server` | Start only FastAPI dev server |
| `make worker` | Start only ARQ background worker |
| `make check` | Format + Lint + Test (no server) |
| `make test` | Run pytest with coverage |
| `make lint` | Run Ruff linter with auto-fix |
| `make format` | Run Black code formatter |
| `make postman-sync` | Update Postman collection from OpenAPI |
| `make vision` | Start Vision Service on port 8001 |
| `make vision-test` | Run Vision Service tests (mocked) |

---

## 🌐 Access the Application

- **API Server**: `http://localhost:8000`
- **Swagger UI Docs**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **Vision Service**: `http://localhost:8001`
- **Vision Swagger**: `http://localhost:8001/docs`

---

## 👁️ Vision Service

Standalone Vision / VLM microservice under `vision-service/`. Same engineering patterns as the main app (routers → services → providers), but runs on **port 8001** so it can scale independently.

### What it does

| Endpoint | Purpose | Providers |
|----------|---------|-----------|
| `POST /api/vision/describe` | Natural-language image description (future RAG image-ingestion hook) | `openai` |
| `POST /api/vision/analyze` | Visual Q&A — ask questions about an image | `openai` |
| `POST /api/vision/detect` | Open-vocabulary object detection + bounding boxes | `openai`, `hf_space`, `local` |
| `GET /health` | Liveness + config snapshot | — |

Each op has two input styles:
- **`/{op}`** — multipart file upload (Swagger-friendly)
- **`/{op}/json`** — base64 JSON body (app-to-app)

All vision endpoints require `X-API-Key` (`VISION_API_KEY`).

### Detection providers (`VISION_DETECT_PROVIDER`)

| Provider | Backend | Needs local GPU? | Notes |
|----------|---------|------------------|-------|
| `openai` | GPT-4o structured boxes | No | Honors `threshold` / confidence |
| `hf_space` | [NVIDIA LocateAnything](https://huggingface.co/spaces/nvidia/LocateAnything) on HF A100 | No | Best way to try the real NVIDIA model; set `HF_TOKEN` for quota |
| `local` | [LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B) on-device | Yes (recommended) | `uv sync --extra local` inside `vision-service/` |

NVIDIA backends always report `confidence=1.0` (`threshold` is a no-op).

### Quick start

```bash
cd vision-service
cp .env.example .env
# set VISION_API_KEY + OPENAI_API_KEY
# optional: VISION_DETECT_PROVIDER=hf_space and HF_TOKEN=...
uv sync
uv run uvicorn app.main:app --port 8001 --reload
# → http://localhost:8001/docs
```

Or from the repo root:

```bash
make vision        # start service
make vision-test   # mocked unit tests
```

### Example detect call

```bash
curl -s -X POST http://localhost:8001/api/vision/detect \
  -H "X-API-Key: your-vision-api-key" \
  -F "file=@photo.jpg" \
  -F 'labels=["flag","person"]'
```

Returns pixel-space boxes `[x1, y1, x2, y2]` plus `provider` and `image_size`.

### Integration with the main app

The main app already has a typed HTTP client stub at `app/vision/client.py` (`VisionClient`) and settings:

- `VISION_SERVICE_URL` (default `http://localhost:8001`)
- `VISION_API_KEY` (must match the vision-service key)

RAG ingestion does **not** call it yet — `describe_image()` is the designed hook for turning images into searchable text later.

More detail: [`vision-service/README.md`](vision-service/README.md)

---

## 📚 API Endpoints

### Authentication

```
POST   /api/auth/signup          → Register user (returns token)
POST   /api/auth/login           → Login (returns token + user data)
GET    /api/auth/me              → Get current user profile
```

### Websites &amp; Pages

```
POST   /api/documents/websites             → Register a new website
GET    /api/documents/websites             → List user's registered websites
GET    /api/documents/websites/{id}        → Get website details
GET    /api/documents/websites/{id}/pages  → List pages for a website (Paginated)
POST   /api/documents/websites/{id}/crawl  → Queue background crawl job
POST   /api/documents/websites/{id}/ingest → Queue background ingestion job
POST   /api/documents/websites/{id}/pipeline → Queue background crawl + ingest job
GET    /api/documents/jobs/{job_id}        → Check background job status
```

### Chat

```
POST   /api/chat                           → Ask question (RAG retrieval + LLM response)
GET    /api/chat/websites/{id}/history     → Get chat history for a website (Paginated)
```

### Vision Service (port 8001)

```
POST   /api/vision/describe                → Describe image (multipart)
POST   /api/vision/describe/json           → Describe image (base64 JSON)
POST   /api/vision/analyze                 → Visual Q&A (multipart)
POST   /api/vision/analyze/json            → Visual Q&A (base64 JSON)
POST   /api/vision/detect                  → Open-vocab detect + boxes (multipart)
POST   /api/vision/detect/json             → Open-vocab detect + boxes (base64 JSON)
GET    /health                             → Liveness + provider config
```

Requires header: `X-API-Key: <VISION_API_KEY>`

---

## 📦 Project Structure

```
rag-docs-platform/
├── app/
│   ├── core/                    # Security, logging, exceptions, middleware, rate limiting
│   ├── models/                  # SQLAlchemy ORM models (User, Website, Page, Chunk, Chat)
│   ├── schemas/                 # Pydantic request/response schemas
│   ├── repositories/            # Database access layer (repository pattern)
│   ├── services/                # Business logic layer
│   ├── routers/                 # API endpoint handlers
│   ├── crawler/                 # Web crawling (Crawl4AI integration)
│   ├── llm/                     # LLM client (OpenAI integration, providers)
│   ├── loaders/                 # Website loader
│   ├── rag/                     # RAG pipeline
│   │   ├── embedding/           # Query/text embeddings
│   │   ├── ingestion/           # Chunking, cleaning, metadata extraction
│   │   ├── retrieval/           # Hybrid search (vector + FTS), RRF, reranking
│   │   ├── vectorstores/        # pgvector store implementation
│   │   └── pipelines/           # Query/ingestion pipelines
│   ├── vision/                  # HTTP client stub for vision-service
│   ├── prompts/                 # System &amp; RAG prompts
│   ├── utils/                   # Text, tokens, markdown utilities
│   ├── worker/                  # ARQ background task definitions
│   ├── config.py                # App configuration (Pydantic settings)
│   ├── database.py              # SQLAlchemy async engine/session setup
│   ├── main.py                  # FastAPI app entry point
│   └── dependencies.py          # Dependency injection (DB, auth, etc.)
├── vision-service/              # Standalone Vision/VLM microservice (port 8001)
│   ├── app/
│   │   ├── core/                # Logging, exceptions, X-API-Key security, middleware
│   │   ├── providers/           # openai / hf_space / local detectors (factory)
│   │   ├── model/               # LocateAnything-3B loader + inference (local)
│   │   ├── preprocessing/       # Image load / validate / normalize
│   │   ├── routers/             # describe / analyze / detect / health
│   │   ├── services/            # Vision business logic
│   │   ├── schemas/             # Request/response models
│   │   ├── config.py            # Vision settings
│   │   └── main.py              # FastAPI entry point
│   ├── tests/                   # Mocked unit tests
│   ├── .env.example
│   └── README.md
├── alembic/                     # Database migrations
├── api-testing/                 # Postman collection &amp; sync scripts
│   ├── custom/                  # Custom Postman test scripts
│   ├── config.yaml              # Postman sync configuration
│   └── sync_postman.py          # Generate Postman from OpenAPI
├── tests/                       # Test suite (28 async tests)
├── scripts/                     # Helper scripts &amp; prompts
├── .github/
│   └── workflows/               # GitHub Actions CI/CD
├── Dockerfile                   # Container image
├── docker-compose.yml           # Local PostgreSQL + Redis (+ vision-service)
├── Makefile                     # Dev commands (run, test, lint, vision, etc.)
├── pyproject.toml               # Dependencies &amp; project config
├── uv.lock                      # Lockfile (uv)
└── README.md                    # This file
```

---

## 🧪 Testing

```bash
# Run all tests with coverage
make test

# Run specific test file
pytest tests/test_auth.py -v

# Run with watch mode
ptw tests/
```

**Current Coverage:** 67% (28/28 tests passing)

### Test Files

- `test_auth.py` — Signup, login, token validation (6 tests)
- `test_chat.py` — RAG chat pipeline, prompt building (6 tests)
- `test_crawler.py` — Website crawling, page parsing (5 tests)
- `test_ingestion.py` — Text cleaning, chunking, reranking (11 tests)

---

## 🔧 Configuration

### Database Connection

Uses SQLAlchemy async sessions with PostgreSQL + pgvector.

### Background Jobs

ARQ (Async Redis Queue) for long-running tasks like crawling and ingestion.

### LLM Configuration

Supports multiple LLM providers via `app/llm/providers.py` (currently OpenAI).

### Embedding Model

Vector embeddings via OpenAI (configurable in `app/rag/embedding/embedder.py`).

---

## 🐳 Docker Deployment

### Local Development

```bash
# Start PostgreSQL and Redis
make db-up

# Run full stack
make run
```

### Production Build

```bash
# Build Docker image
docker build -t rag-docs-platform .

# Run container with env file
docker run -p 8000:8000 --env-file .env rag-docs-platform
```

---

## 📝 Database Schema

### Users Table
- `id` (UUID) — Primary key
- `email` (String) — Unique email
- `password_hash` (String) — Hashed password
- `full_name` (String) — User's name
- `is_active` (Boolean) — Account status
- `created_at` (Timestamp) — Registration time

### Websites Table
- `id` (UUID) — Primary key
- `user_id` (FK) — Website owner
- `name` (String) — Website name
- `base_url` (String) — Root URL
- `total_pages` (Integer) — Page count
- `created_at` (Timestamp)

### Pages Table
- `id` (UUID) — Primary key
- `website_id` (FK) — Parent website
- `url` (String) — Page URL
- `title` (String) — Page title
- `markdown` (Text) — Page content
- `content_hash` (String) — Deduplication hash
- `created_at` (Timestamp)

### Chunks Table
- `id` (UUID) — Primary key
- `page_id` (FK) — Source page
- `content` (Text) — Chunk text
- `embedding` (pgvector) — Vector embedding (1536 dims)
- `metadata` (JSON) — Chunk metadata
- `created_at` (Timestamp)

### Chat Table
- `id` (UUID) — Primary key
- `user_id` (FK) — Chat owner
- `website_id` (FK) — Associated website
- `question` (Text) — User question
- `answer` (Text) — LLM answer
- `retrieved_context` (JSON) — Retrieved chunks
- `created_at` (Timestamp)

---

## 🔐 Security

- **JWT Authentication** — Secure token-based auth using python-jose
- **Password Hashing** — Argon2 algorithm with pwdlib
- **User Isolation** — Strict ownership checks on all data
- **CORS Configured** — Customizable via settings
- **Rate Limiting** — In-memory sliding-window IP rate limiter
- **Input Validation** — Pydantic models for all requests

---

## 📊 Performance Considerations

- **Hybrid Search** — Combines semantic similarity (pgvector) and full-text search
- **Reciprocal Rank Fusion** — Smart merging of search results
- **Concurrent Embedding** — Async concurrent embedding generation during ingestion
- **Asynchronous Background Tasks** — ARQ workers handle long-running jobs
- **Pagination** — All list endpoints support `limit` and `offset`

---

## 🤝 Contributing

1. Fork the repo
2. Create feature branch: `git checkout -b feature/your-feature`
3. Make changes and run checks: `make check`
4. Commit: `git commit -m "feat: your feature"`
5. Push: `git push origin feature/your-feature`
6. Open a Pull Request

---

## 📄 License

MIT License — See LICENSE file for details.

---

## 💬 Support

For issues, questions, or suggestions, please open a GitHub issue.

---

**Built with ❤️ using FastAPI, LlamaIndex, ARQ, PostgreSQL, and Vision/VLM**
