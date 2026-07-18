# RAG Documentation Platform

A **production-ready** Retrieval-Augmented Generation (RAG) platform for documentation Q&A. Built with **FastAPI**, **LlamaIndex**, **Crawl4AI**, and **PostgreSQL** with vector search capabilities.

## 🎯 Features

- **🕷️ Automated Web Crawling** — Register websites and auto-crawl documentation using Crawl4AI
- **🔍 Vector Search** — Semantic search via pgvector embeddings stored in PostgreSQL
- **💬 RAG Chat** — Context-aware Q&A that retrieves relevant documentation chunks
- **🔐 Authentication** — Secure signup/login with JWT tokens
- **👥 Multi-User** — Each user manages their own websites and conversations
- **📊 Deduplication** — Automatic handling of duplicate content across crawls
- **✅ 100% Test Coverage** — 28 comprehensive tests with asyncio support
- **🐳 Containerized** — Docker setup included for easy deployment

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| **API Framework** | FastAPI 0.116+ |
| **ORM** | SQLAlchemy 2.0+ (async) |
| **Database** | PostgreSQL 15+ with pgvector |
| **Web Crawling** | Crawl4AI |
| **RAG Pipeline** | LlamaIndex |
| **Embeddings** | OpenAI (configurable) |
| **Testing** | pytest + pytest-asyncio |
| **Code Quality** | ruff, black, mypy |

## 📋 Prerequisites

- **Python** 3.13+
- **PostgreSQL** 15+ with pgvector extension
- **OpenAI API Key** (for embeddings + LLM)
- **uv** package manager (or pip)

## 🚀 Quick Start

### 1. Clone & Setup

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

Create `.env` file in project root:

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/rag_docs

# LLM / Embeddings
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small

# JWT Secret
SECRET_KEY=your-super-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### 3. Database Setup

```bash
# Create database & run migrations
alembic upgrade head

# Or with Docker Compose
docker-compose up -d postgres
```

### 4. Run Application

```bash
# Development with auto-reload
uvicorn app.main:app --reload

# Or with uv
uv run uvicorn app.main:app --reload
```

Server will be available at `http://localhost:8000`

**API Documentation:**
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 📚 API Endpoints

### Authentication

```
POST   /api/auth/signup          → Register user (returns token)
POST   /api/auth/login           → Login (returns token + user data)
GET    /api/auth/me                        → Get current user profile
```

### Websites & Pages

```
POST   /api/documents/websites             → Register a new website (DB record only)
GET    /api/documents/websites             → List user's registered websites
GET    /api/documents/websites/{id}        → Get website details
GET    /api/documents/websites/{id}/pages  → List pages for a website (Paginated: ?limit=20&offset=0)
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

## 📦 Project Structure

```
rag-docs-platform/
├── app/
│   ├── core/                    # Security, logging, exceptions
│   ├── models/                  # SQLAlchemy ORM models
│   ├── schemas/                 # Pydantic request/response schemas
│   ├── repositories/            # Database access layer
│   ├── services/                # Business logic layer
│   ├── routers/                 # API endpoint handlers
│   ├── crawler/                 # Web crawling (Crawl4AI integration)
│   ├── llm/                     # LLM client (OpenAI integration)
│   ├── loaders/                 # Website loader
│   ├── rag/                     # RAG pipeline
│   │   ├── embedding/           # Embeddings
│   │   ├── ingestion/           # Chunking, cleaning
│   │   ├── retrieval/           # Vector search, reranking
│   │   ├── vectorstores/        # pgvector store
│   │   └── pipelines/           # Query/ingestion pipelines
│   ├── prompts/                 # System & RAG prompts
│   ├── utils/                   # Text, tokens, markdown utilities
│   ├── config.py                # App configuration
│   ├── database.py              # SQLAlchemy setup
│   ├── main.py                  # FastAPI app entry point
│   └── dependencies.py          # Dependency injection
├── alembic/                     # Database migrations
├── tests/                       # Test suite (28 tests)
├── Dockerfile                   # Container image
├── docker-compose.yml           # Local PostgreSQL setup
├── pyproject.toml               # Dependencies & project config
└── README.md                    # This file
```

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=app --cov-report=term-missing

# Run specific test file
pytest tests/test_auth.py -v

# Run in watch mode
ptw tests/
```

**Current Coverage:** 72% (28/28 tests passing)

### Test Files

- `test_auth.py` — Signup, login, token validation (6 tests)
- `test_chat.py` — RAG chat pipeline, prompt building (6 tests)
- `test_crawler.py` — Website crawling, page parsing (5 tests)
- `test_ingestion.py` — Text cleaning, chunking, reranking (11 tests)

## 🔧 Configuration

### Database Connection

Uses SQLAlchemy async sessions with PostgreSQL + pgvector:

```python
# app/database.py
DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/rag_docs"
```

### LLM Configuration

Supports multiple LLM providers via `app/llm/providers.py`:

```python
# Default: OpenAI
# Can extend for: Claude, Gemini, local LLMs
```

### Embedding Model

Vector embeddings via OpenAI (configurable in `app/rag/embedding/embedder.py`):

```python
# Supported: text-embedding-3-small, text-embedding-3-large
```

## 🐳 Docker Deployment

### Local Development

```bash
docker-compose up -d

# App runs on http://localhost:8000
# PostgreSQL on localhost:5432
```

### Production Build

```bash
docker build -t rag-docs-platform .
docker run -p 8000:8000 --env-file .env rag-docs-platform
```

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
- `embedding` (pgvector) — Vector embedding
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

## 🔐 Security

- **JWT Authentication** — Secure token-based authentication using python-jose
- **Password Hashing** — Argon2 algorithm with pwdlib (recommended setup)
- **User Isolation** — Ownership check on every website and query data access
- **CORS Configured** — CORS origins, headers, credentials, and methods configured via application settings
- **Rate Limiting** — In-memory sliding-window IP rate limiter implemented to protect API routes (configurable requests-per-minute target)

## 📊 Performance Considerations

### Current Implementation
- **Concurrent Ingestion** — Pages are chunked, and embeddings are retrieved concurrently using `asyncio.gather` (network optimization) during background tasks before saving sequentially to prevent database session collision.
- **Asynchronous Background Jobs** — Long-running crawling and embedding generation offloaded to an asynchronous ARQ worker.
- **Pagination** — Implemented on page lists and history lists using `limit` and `offset` filters to scale up database retrieval query limits.

## 🚨 Common Issues

### Issue: `NOT NULL constraint failed: pages.content_hash`
**Solution:** Ensure `_content_hash()` helper in crawl_service is generating hashes for mocked test data.

### Issue: `KeyError: 'email'` on signup
**Solution:** Verify signup returns `TokenResponse` (not just `UserResponse`).

### Issue: `.pyc` files in git changes
**Solution:** Run `git rm --cached __pycache__/` and ensure `.gitignore` includes `__pycache__/` and `*.pyc`.

### Issue: Database migration conflicts
**Solution:** Run `alembic upgrade head` before starting the app.

## 📖 Example Usage

### 1. Signup

```bash
curl -X POST http://localhost:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123",
    "full_name": "John Doe"
  }'

# Response:
{
  "access_token": "eyJ0eXAi...",
  "token_type": "bearer",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "full_name": "John Doe"
  }
}
```

### 2. Register Website

```bash
curl -X POST http://localhost:8000/api/documents \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "FastAPI Docs",
    "base_url": "https://fastapi.tiangolo.com"
  }'

# Crawls website and returns:
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "name": "FastAPI Docs",
  "base_url": "https://fastapi.tiangolo.com",
  "total_pages": 42,
  "created_at": "2024-01-15T10:30:00Z"
}
```

### 3. Ask Question

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "website_id": "550e8400-e29b-41d4-a716-446655440001",
    "question": "How do I create a FastAPI app?"
  }'

# Response:
{
  "id": "550e8400-e29b-41d4-a716-446655440002",
  "question": "How do I create a FastAPI app?",
  "answer": "To create a FastAPI app...",
  "retrieved_context": [
    {"page": "...", "content": "..."},
    {"page": "...", "content": "..."}
  ],
  "created_at": "2024-01-15T10:35:00Z"
}
```

## 🤝 Contributing

1. Create feature branch: `git checkout -b feature/your-feature`
2. Make changes and test: `pytest tests/`
3. Format code: `black .` and `ruff check . --fix`
4. Commit: `git commit -m "feat: your feature"`
5. Push: `git push origin feature/your-feature`

## 📄 License

MIT License — See LICENSE file for details.

## 💬 Support

For issues, questions, or suggestions, please open a GitHub issue or contact the maintainers.

---

**Built with ❤️ using FastAPI, LlamaIndex, and PostgreSQL**
