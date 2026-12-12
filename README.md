# 🤖 RAG Docs Platform — Docs Q&A + Live Vision

A **production-grade** multi-service AI platform:

- **RAG API** — crawl documentation sites, ingest them, and answer questions over them (FastAPI + LlamaIndex + pgvector).
- **Vision service** — a standalone VLM microservice for image **describe / analyze / detect**, plus **live camera object detection** over WebSocket.
- **Frontend** — a Next.js 16 app with a real-time camera detection UI (canvas overlay, ~60fps render loop over a slow model).

Three deployables, one repo, one set of engineering conventions.

---

## 🧠 AetherOS — Agentic Business OS

The RAG API also hosts **AetherOS**: a multi-tenant "business operating system"
where small businesses describe goals in plain language ("Sell my products in
Lahore with 100k budget") and governed agents plan and execute them. It
**runs fully offline by default**: agents use a deterministic heuristic engine
and local hashing embeddings, so **no AI API key is needed** (`AGENT_ENGINE=heuristic`).

```mermaid
flowchart LR
  U[Owner / team] -->|httpOnly cookies| FE[Next.js dashboard<br/>/api/aos BFF proxy]
  FE --> API[FastAPI · AetherOS routers]
  EXT[MCP clients<br/>X-API-Key] -->|JSON-RPC| MCP[/mcp/business-data<br/>/mcp/business-actions/]
  A2AIN[External agents] -->|A2A JSON-RPC| A2A[/a2a + agent card/]
  API --> GOAL[Planner agent<br/>intent · slots · risk · cost]
  GOAL --> WF[Durable workflow engine<br/>checkpoint per node · interrupts · retries]
  WF --> SUP[Supervisor]
  SUP --> AG[Marketing · Sales · Support<br/>Inventory · Analytics · Quality]
  AG -->|proposed actions| EXE[Governed tool executor]
  MCP --> EXE
  EXE --> POL[Policy engine<br/>approval matrix]
  POL -->|require approval| APR[HITL approvals<br/>args-hash bound · HMAC · TTL · single use]
  EXE --> INT[Simulated email / CRM / messaging]
  EXE --> AUD[(Hash-chained audit log)]
  AG -. A2A, circuit breaker .-> MKT[External marketing agent :8010]
  API --> MEM[Memory manager<br/>write policies · encryption · TTL]
  API --> DB[(PostgreSQL · 26 workspace-scoped tables)]
  WK[ARQ worker] --> WF
```

**Try it in 3 commands** (after the normal setup below):

```bash
make migrate-upgrade && make seed      # 3 demo businesses, password DemoPass123!
make server                            # API on :8000
cd frontend && pnpm dev                # dashboard on :3001 → owner@glowskincare.demo
```

| Area | What you get | Where |
|------|--------------|-------|
| Onboarding | 6-step wizard → operating blueprint + readiness score | `/api/onboarding`, `/onboarding` |
| Command center | NL goal → plan, clarifying questions, approval points, cost estimate | `/api/goals`, `/command` |
| Workflows | `sell_products`, `lead_to_sale`, `support_resolution`, `launch_business`, `executive_report`; crash-safe resume | `/api/workflows`, `/workflows` |
| Governance | policy engine, approval queue, tamper-evident audit chain, agent permissions | `/api/approvals`, `/api/governance` |
| MCP | 19 tools on 2 JSON-RPC servers (HTTP + stdio, no SDK) | `/mcp/*`, `make mcp-stdio WS=<id>` |
| A2A | agent card, inbound tasks, external-agent registry, standalone partner agent | `/.well-known/agent-card.json`, `services/external-marketing-agent` |
| Security | API keys (scoped, hashed, rotatable), refresh-token rotation + reuse detection, login throttling, tenant isolation, PII-redacted logs | `/api/workspace`, `/api/auth/refresh` |
| Evaluation | 100 golden cases across 5 suites, CI-gated | `make eval` → `evaluations/reports/latest.html` |

Deep dives: [Developer guide (file by file + concepts)](docs/aetheros/DEVELOPER_GUIDE.md) ·
[Architecture](docs/aetheros/ARCHITECTURE.md) ·
[Threat model](docs/aetheros/THREAT_MODEL.md) ·
[Evaluation strategy](docs/aetheros/EVALUATION_STRATEGY.md) ·
[Project status](docs/aetheros/PROJECT_STATUS.md)

---

## 🗺️ Architecture

```
┌──────────────────────────┐
│  frontend/  (Next.js 16) │  :3001 (dev)
│  ├─ /vision/live         │  webcam + canvas overlay
│  └─ /api/vision/ticket   │  server route — holds VISION_API_KEY
└───────┬──────────────┬───┘
        │ HTTPS        │ WebSocket (?ticket=…)
        │ (ticket)     │
        ▼              ▼
┌──────────────────────────┐        ┌──────────────────────────┐
│  vision-service/         │ :8001  │  app/  (RAG API)         │ :8000
│  describe / analyze      │        │  auth · documents · chat │
│  detect  / WS stream     │◀───────│  app/vision/client.py    │
│  providers:              │  (stub)│                          │
│   openai │ hf_space      │        │  ARQ worker · Crawl4AI   │
│          │ local (GPU)   │        │  LlamaIndex · pgvector   │
└──────────────────────────┘        └────────┬─────────────────┘
                                             │
                              ┌──────────────┴──────────────┐
                              ▼                             ▼
                     PostgreSQL 16 + pgvector          Redis 7 (ARQ)
                              │
                              └── Langfuse (observability, :3000)
```

| Service | Path | Port | Run with |
|---------|------|------|----------|
| RAG API | `app/` | 8000 | `make server` / `make run` |
| Background worker | `app/worker/` | — | `make worker` |
| Vision service | `vision-service/` | 8001 | `make vision` |
| Frontend | `frontend/` | 3001 (dev) | `cd frontend && pnpm dev` |
| Langfuse UI | docker | 3000 | `make observability-up` |

> ⚠️ **Port 3000 clash:** Langfuse takes `:3000`. If you run the observability stack, start Next.js on another port (`pnpm dev -p 3001`) — otherwise `next dev` will fail to bind or silently move.

---

## 🎯 Features

### RAG platform
- **🕷️ Automated Web Crawling** — register websites and auto-crawl docs using Crawl4AI
- **🔍 Hybrid Search** — semantic (pgvector) + keyword (FTS) with Reciprocal Rank Fusion
- **💬 RAG Chat** — context-aware Q&A over retrieved documentation chunks
- **🔐 Auth + Multi-User Isolation** — JWT signup/login, strict per-user ownership checks
- **⚡ Background Jobs** — ARQ async task queue for crawl / ingest / full pipeline
- **📊 Content Deduplication** — content-hash dedup across crawls
- **🔬 Observability** — Langfuse tracing + Sentry error tracking

### Vision service
- **👁️ Describe / Analyze / Detect** — VLM endpoints with multipart *and* base64-JSON input styles
- **🎯 Open-Vocabulary Detection** — free-text labels ("red car", "fire extinguisher"), no fixed class list
- **🔌 Pluggable Providers** — `openai`, `hf_space` (NVIDIA LocateAnything on HF A100), `local` (LocateAnything-3B on GPU)
- **🎥 Live Camera Detection** — pull-based WebSocket stream, HMAC ticket auth, session caps

### Frontend
- **📷 Real-Time Overlay** — 60fps canvas render loop decoupled from the ~0.2fps model loop
- **🔒 Secret-Safe** — API key never leaves the server; browser gets a 60s signed ticket
- **🎨 shadcn/ui + Tailwind v4** — dark mode, typed env, zod-validated WS protocol

### Engineering
- **🧪 Tests** — 28 RAG tests + 55 vision tests (fully mocked — no network, no GPU)
- **🐳 Containerized** — docker-compose with `app` / `observability` profiles
- **📮 Auto Postman Sync** — generate a Postman collection from the OpenAPI spec, no server needed
- **🎨 Code Quality** — Black, Ruff, MyPy, ESLint, TypeScript strict

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| **API framework** | FastAPI 0.116+ |
| **Frontend** | Next.js 16 (App Router) · React 19 · TypeScript 5 |
| **UI** | Tailwind CSS v4 · shadcn/ui · Base UI · lucide · sonner |
| **Client state** | TanStack Query · Zustand · zod |
| **Background tasks** | ARQ (async Redis queue) |
| **ORM / DB** | SQLAlchemy 2.0 async · PostgreSQL 16 + pgvector |
| **Web crawling** | Crawl4AI |
| **RAG pipeline** | LlamaIndex |
| **Embeddings** | OpenAI `text-embedding-3-small` (configurable) |
| **Vision / VLM** | OpenAI GPT-4o · NVIDIA LocateAnything (HF Space / local 3B) |
| **Live streaming** | FastAPI WebSockets + HMAC tickets |
| **Observability** | Langfuse (tracing) · Sentry (errors) |
| **Testing** | pytest · pytest-asyncio · pytest-cov |
| **Tooling** | uv (Python) · pnpm (JS) · ruff · black · mypy · eslint |

---

## 📋 Prerequisites

- **Python** 3.13+ and **uv**
- **Node** 20+ and **pnpm** (frontend only)
- **PostgreSQL** 15+ with the `pgvector` extension
- **Redis** 7+ (ARQ)
- **OpenAI API key** (embeddings, LLM, vision)
- **Docker** (optional — only for the Langfuse observability stack)

---

## 🚀 Quick Start

### 1. Clone & install

```bash
git clone <repo-url>
cd rag-docs-platform
uv sync
```

### 2. Configure

```bash
cp .env.example .env                              # RAG API
cp vision-service/.env.example vision-service/.env # Vision service
cp frontend/.env.example frontend/.env.local       # Frontend
```

Minimum you must fill in:

| File | Key | Note |
|------|-----|------|
| `.env` | `DATABASE_URL`, `REDIS_URL`, `OPENAI_API_KEY`, `SECRET_KEY` | — |
| `vision-service/.env` | `OPENAI_API_KEY`, `VISION_API_KEY` | `openssl rand -hex 32` |
| `frontend/.env.local` | `VISION_API_KEY` | **must match** the vision-service value |

### 3. Start infrastructure

```bash
sudo systemctl start postgresql redis-server   # this repo uses SYSTEM Postgres/Redis
make db-up                                     # prints a reminder (no-op — not docker)
make migrate-upgrade                           # apply Alembic migrations
```

### 4. Run the stack

Each service in its own terminal:

```bash
make run       # ① format → lint → test → migrate → postman sync → API + worker  (:8000)
make vision    # ② vision service                                                (:8001)
cd frontend && pnpm install && pnpm dev          # ③ frontend                    (:3001)
```

Then open **http://localhost:3001/vision/live** and point your camera at something.

---

## 🌐 Access points

| What | URL |
|------|-----|
| Frontend | `http://localhost:3001` |
| Live detection | `http://localhost:3001/vision/live` |
| RAG API | `http://localhost:8000` |
| RAG Swagger / ReDoc | `http://localhost:8000/docs` · `/redoc` |
| Vision service | `http://localhost:8001` |
| Vision Swagger | `http://localhost:8001/docs` |
| Langfuse | `http://localhost:3000` |

---

## 🎥 Live Camera Detection

The headline feature: point your webcam at anything, type what to look for in plain English, and watch boxes track it.

### The problem it solves

The `hf_space` provider takes **~5 seconds per frame** (~0.2 FPS). A naive client that pushes frames on a `setInterval` builds a queue and ends up drawing boxes from 40 seconds ago. So the system runs **two loops at different speeds**:

| Loop | Rate | Owner | Job |
|------|------|-------|-----|
| **Render** | ~60fps | browser (`requestAnimationFrame`) | draw video + last known boxes, never blocks |
| **Detect** | provider-paced | server | re-anchor boxes to ground truth |

Boxes are sent as **coordinates** and drawn client-side on a canvas overlay — the server never burns rectangles into pixels. Older boxes fade as they go stale, so the UI is honest about what it knows.

### Pull-based protocol

The server asks for a frame only when it is free; the client captures the *current* frame at that instant.

```
client                                    server
  │  ── connect ?ticket=… ────────────▶     │
  │  ◀──────────────── session_ready ──     │  provider, pacing, frame caps
  │  ── configure {labels} ───────────▶     │
  │  ◀──────────────── request_frame ──     │  "I'm free, send one"
  │  ── frame {frame_id, jpeg b64} ───▶     │
  │                                         │  detect() … ~5s
  │  ◀───────────────── detections ────     │  boxes + latency_ms
  │  ◀──────────────── request_frame ──     │  loop sustains itself
```

This **self-tunes**: a faster provider yields a higher rate, a slower one a lower rate — with no queue, no unbounded memory, no stale boxes. An in-flight guard (`StreamSession.busy`) drops frames that arrive mid-detection, so the invariant holds even against a misbehaving client.

Message shapes live in `vision-service/app/schemas/stream.py` (source of truth), mirrored by zod schemas in `frontend/src/features/vision/lib/protocol.ts` — parsed at runtime, not just typed.

### Auth: why tickets, not `X-API-Key`

Browsers **cannot set custom headers on a WebSocket**, and `VISION_API_KEY` must never reach a client bundle. So:

1. The frontend's **server-side** route `POST /api/vision/ticket` calls the vision service with `X-API-Key`.
2. It gets back a short-lived **HMAC ticket** and hands only that to the browser.
3. The browser connects to `ws://…/api/vision/stream?ticket=<ticket>` and the service verifies with `hmac.compare_digest`.

The signing algorithm exists in exactly one place (`vision-service/app/core/security.py`) — the frontend never reimplements HMAC, so the two can't drift. TTL is 60s because the ticket travels in a URL and may land in access logs.

### Guardrails

`hf_space` runs on Hugging Face's shared ZeroGPU fair-use quota, and continuous streaming burns a free account fast (~720 calls/hour).

| Setting | Default | Purpose |
|---------|---------|---------|
| `STREAM_MAX_SESSIONS` | 2 | Concurrent live sessions; excess closed with `4429` |
| `STREAM_MIN_INTERVAL_MS` | 500 | Server-side rate floor |
| `STREAM_IDLE_TIMEOUT_S` | 60 | Reclaims slots from vanished clients (`4408`) |
| `STREAM_TICKET_TTL_S` | 60 | Ticket lifetime |
| `STREAM_MAX_FRAME_DIMENSION` | 1280 | Rejects oversized frames — downscale client-side |

**Close codes:** `4401` auth failed · `4429` at capacity · `4408` idle timeout.

Frame-level failures (corrupt image, provider outage) come back as recoverable `{"type":"error"}` messages — one bad frame never kills the session. The client reconnects with backoff, up to 5 attempts.

---

## 👁️ Vision Service

Standalone VLM microservice under `vision-service/`, on **port 8001** so it scales independently. Same conventions as the main app: `routers → services → providers`.

| Endpoint | Purpose | Providers |
|----------|---------|-----------|
| `POST /api/vision/describe` | Natural-language image description | `openai` |
| `POST /api/vision/analyze` | Visual Q&A — ask questions about an image | `openai` |
| `POST /api/vision/detect` | Open-vocabulary detection + bounding boxes | `openai`, `hf_space`, `local` |
| `POST /api/vision/stream/ticket` | Mint a live-session ticket (`X-API-Key`) | — |
| `WS /api/vision/stream` | Live camera detection loop | same as detect |
| `GET /health` | Liveness + config snapshot | — |

Every op has two input styles: **`/{op}`** (multipart upload, Swagger-friendly) and **`/{op}/json`** (base64 body, app-to-app). All HTTP vision endpoints require `X-API-Key`.

### Detection providers (`VISION_DETECT_PROVIDER`)

| Provider | Backend | Local GPU? | Notes |
|----------|---------|------------|-------|
| `openai` | GPT-4o structured boxes | No | Honors `threshold` |
| `hf_space` | [NVIDIA LocateAnything](https://huggingface.co/spaces/nvidia/LocateAnything) on HF A100 | No | Best way to try the real NVIDIA model; set `HF_TOKEN` for quota |
| `local` | [LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B) on-device | Yes | `uv sync --extra local` inside `vision-service/` |

Both NVIDIA backends emit boxes but **no confidence scores** — `threshold` is a no-op there and every detection reports `confidence=1.0`. The active provider is reported in every response and at `/health`.

### Example detect call

```bash
curl -s -X POST http://localhost:8001/api/vision/detect \
  -H "X-API-Key: your-vision-api-key" \
  -F "file=@photo.jpg" \
  -F 'labels=["flag","person"]'
```

Returns pixel-space boxes `[x1, y1, x2, y2]` plus `provider` and `image_size`.

### Integration with the RAG app

The main app ships a typed HTTP client stub at `app/vision/client.py` (`VisionClient`) with `VISION_SERVICE_URL` / `VISION_API_KEY` settings. RAG ingestion does **not** call it yet — `describe_image()` is the designed hook for turning images into searchable text later.

More detail: [`vision-service/README.md`](vision-service/README.md) · [`vision-service/LEARNING_GUIDE.md`](vision-service/LEARNING_GUIDE.md)

---

## 🖥️ Frontend

Next.js 16 App Router app in `frontend/`.

```bash
cd frontend
cp .env.example .env.local     # set VISION_API_KEY to match vision-service
pnpm install
pnpm dev                       # http://localhost:3001 (default; avoids Langfuse :3000)
```

| Script | Does |
|--------|------|
| `pnpm dev` | Dev server on **:3001** (avoids Langfuse on :3000) |
| `pnpm build` / `pnpm start` | Production build / serve |
| `pnpm lint` | ESLint |
| `pnpm typecheck` | `tsc --noEmit` |
| `pnpm gen:api` | Regenerate REST types from the vision OpenAPI spec |

### Env boundary

| Var | Visibility | Purpose |
|-----|-----------|---------|
| `VISION_SERVICE_URL` | server only | Internal base URL for the ticket route |
| `VISION_API_KEY` | server only | Shared secret — **no `NEXT_PUBLIC_` prefix, by design** |
| `NEXT_PUBLIC_VISION_WS_URL` | client | WebSocket origin the browser dials |

`src/lib/env.ts` parses these with zod and **fails fast at boot**, with separate server/client schemas; `serverEnv()` throws outright if called from the browser, so one stray import can't leak the key.

### Structure

```
frontend/src/
├── app/
│   ├── (dashboard)/vision/live/page.tsx   # server component shell
│   └── api/vision/ticket/route.ts         # BFF — mints WS tickets
├── components/ui/                         # shadcn primitives
└── features/vision/
    ├── components/                        # live-detection, camera-feed, HUD, prompt
    ├── hooks/                             # use-camera, use-detection-socket
    ├── lib/                               # protocol (zod) · capture · draw
    └── CONCEPTS.md                        # deep dive on the whole feature
```

Deep dive: [`frontend/src/features/vision/CONCEPTS.md`](frontend/src/features/vision/CONCEPTS.md) · file-by-file walkthrough: [`LIVE_DETECTION_FILE_BY_FILE.md`](LIVE_DETECTION_FILE_BY_FILE.md)

---

## 📚 API Endpoints

### RAG API (port 8000)

```
POST   /api/auth/signup                      → Register user (returns token)
POST   /api/auth/login                       → Login (returns token + user)
GET    /api/auth/me                          → Current user profile

POST   /api/documents/websites               → Register a website
GET    /api/documents/websites               → List user's websites
GET    /api/documents/websites/{id}          → Website details
GET    /api/documents/websites/{id}/pages    → List pages (paginated)
POST   /api/documents/websites/{id}/crawl    → Queue crawl job
POST   /api/documents/websites/{id}/ingest   → Queue ingestion job
POST   /api/documents/websites/{id}/pipeline → Queue crawl + ingest
GET    /api/documents/jobs/{job_id}          → Job status

POST   /api/chat                             → Ask a question (RAG + LLM)
GET    /api/chat/websites/{id}/history       → Chat history (paginated)
```

### Vision service (port 8001) — requires `X-API-Key`

```
POST   /api/vision/describe        /describe/json   → Image description
POST   /api/vision/analyze         /analyze/json    → Visual Q&A
POST   /api/vision/detect          /detect/json     → Open-vocab detect + boxes
POST   /api/vision/stream/ticket                    → Mint live-session ticket
WS     /api/vision/stream?ticket=…                  → Live detection loop
GET    /health                                      → Liveness + provider config
```

### Frontend routes (port 3001)

```
GET    /                        → Landing
GET    /vision/live             → Live camera detection
POST   /api/vision/ticket       → Server-side ticket proxy (no auth from browser)
```

---

## 📦 Project Structure

```
rag-docs-platform/
├── app/                          # RAG API (FastAPI, :8000)
│   ├── core/                     # Security, logging, exceptions, middleware, rate limiting
│   ├── models/                   # SQLAlchemy ORM (User, Website, Page, Chunk, Chat)
│   ├── schemas/                  # Pydantic request/response models
│   ├── repositories/             # Data access layer
│   ├── services/                 # Business logic
│   ├── routers/                  # auth · documents · chat
│   ├── crawler/                  # Crawl4AI integration
│   ├── llm/                      # LLM client + providers
│   ├── loaders/                  # Website loader
│   ├── rag/
│   │   ├── embedding/            # Query/text embeddings
│   │   ├── ingestion/            # Chunking, cleaning, metadata
│   │   ├── retrieval/            # Hybrid search, RRF, reranking
│   │   ├── vectorstores/         # pgvector store
│   │   └── pipelines/            # Query / ingestion pipelines
│   ├── observability/            # Langfuse tracer + Sentry error tracker
│   ├── vision/                   # Typed HTTP client stub for vision-service
│   ├── prompts/ utils/ worker/   # Prompts · helpers · ARQ tasks
│   └── config.py database.py main.py dependencies.py
│
├── vision-service/               # Vision/VLM microservice (:8001)
│   ├── app/
│   │   ├── core/                 # Logging, exceptions, X-API-Key + HMAC tickets
│   │   ├── providers/            # openai · hf_space · local (factory)
│   │   ├── model/                # LocateAnything-3B loader + inference
│   │   ├── preprocessing/        # Image load / validate / normalize
│   │   ├── streaming/            # StreamSession — pacing, in-flight guard, capacity
│   │   ├── routers/              # describe · analyze · detect · stream · health
│   │   ├── schemas/              # Includes stream.py — WS protocol source of truth
│   │   └── config.py main.py
│   ├── tests/                    # 55 mocked tests (incl. 25 stream tests)
│   ├── Dockerfile  README.md  LEARNING_GUIDE.md
│
├── frontend/                     # Next.js 16 app (:3001 dev)
│   └── src/                      # app/ · components/ · features/vision/ · lib/
│
├── alembic/                      # Database migrations
├── api-testing/                  # Postman collection + OpenAPI sync
├── tests/                        # RAG test suite (28 async tests)
├── scripts/                      # Helper scripts & prompts
├── .github/workflows/            # CI
├── docker-compose.yml            # Profiles: app · observability
├── Makefile                      # run · server · worker · vision · migrate · …
├── LIVE_DETECTION_FILE_BY_FILE.md
└── pyproject.toml  uv.lock  README.md
```

---

## 🧰 Make Commands

| Command | Description |
|---------|-------------|
| `make help` | List all commands |
| `make run` | Full pipeline: format → lint → test → migrate → postman sync → Langfuse → API + worker |
| `make server` | Langfuse + migrate + FastAPI dev server (:8000) |
| `make worker` | ARQ background worker only |
| `make vision` | Vision service (:8001) |
| `make vision-test` | Vision test suite (mocked — no network/GPU) |
| `make check` | format + lint + test, no server |
| `make test` | pytest with coverage |
| `make lint` / `make format` | Ruff (autofix) / Black |
| `make postman-sync` | OpenAPI → Postman collection |
| `make db-up` | Reminder for system Postgres/Redis (not docker) |
| `make observability-up` / `-down` | Langfuse stack (docker) |
| `make migrate-generate` | Autogenerate a migration — **auto-deletes it if empty** |
| `make migrate-upgrade` / `-downgrade` | Apply / roll back one step |
| `make migrate-history` / `migrate-reset` | History / ⚠️ roll back everything |

`make migrate-generate MSG="add users table"` sets a custom message.

---

## 🧪 Testing

```bash
make test          # RAG API — pytest with coverage
make vision-test   # Vision service — fully mocked
cd frontend && pnpm typecheck && pnpm lint
```

| Suite | Tests | Covers |
|-------|-------|--------|
| `tests/test_auth.py` | 6 | Signup, login, token validation |
| `tests/test_chat.py` | 6 | RAG chat pipeline, prompt building |
| `tests/test_crawler.py` | 5 | Website crawling, page parsing |
| `tests/test_ingestion.py` | 11 | Text cleaning, chunking, reranking |
| `vision-service/tests/test_stream.py` | 25 | Ticket auth, pacing, capacity, close codes |
| `vision-service/tests/test_providers.py` | 9 | Provider factory + each backend |
| `vision-service/tests/test_preprocessing.py` | 7 | Image load / validate / normalize |
| `vision-service/tests/test_describe.py` | 6 | Describe endpoint (both input styles) |
| `vision-service/tests/test_detect.py` | 4 | Detect endpoint + box shape |
| `vision-service/tests/test_analyze.py` | 3 | Visual Q&A |
| `vision-service/tests/test_health.py` | 1 | Health/config snapshot |

Vision tests are fully mocked — no network calls, no model downloads, no GPU.

---

## 🐳 Docker

```bash
make observability-up            # Langfuse only (profile: observability)
docker compose --profile app up  # api + worker + vision-service + db + redis
```

The `app` profile is for production-style runs; in dev use `make run` / `make vision` against system Postgres and Redis. The bundled vision image is **CPU-only** (OpenAI provider) — the local NVIDIA detector needs a GPU image plus `--extra local` deps.

---

## 📝 Database Schema

**users** — `id` (UUID PK) · `email` (unique) · `password_hash` · `full_name` · `is_active` · `created_at`

**websites** — `id` (UUID PK) · `user_id` (FK) · `name` · `base_url` · `total_pages` · `created_at`

**pages** — `id` (UUID PK) · `website_id` (FK) · `url` · `title` · `markdown` · `content_hash` (dedup) · `created_at`

**chunks** — `id` (UUID PK) · `page_id` (FK) · `content` · `embedding` (pgvector, 1536d) · `metadata` (JSON) · `created_at`

**chats** — `id` (UUID PK) · `user_id` (FK) · `website_id` (FK) · `question` · `answer` · `retrieved_context` (JSON) · `created_at`

---

## 🔐 Security

- **JWT authentication** — token-based auth via python-jose
- **Argon2 password hashing** — pwdlib
- **User isolation** — ownership checks on every data path
- **Service-to-service auth** — `X-API-Key` shared secret for the vision service
- **WebSocket tickets** — short-lived HMAC tickets verified with `compare_digest`; the API key never enters a browser bundle
- **Fail-fast env validation** — zod on the frontend, pydantic-settings on both backends
- **Rate limiting** — in-memory sliding-window IP limiter (API) + session caps and frame-size limits (stream)
- **CORS + input validation** — configurable origins, Pydantic models on every request

---

## 📊 Performance Notes

- **Hybrid search** — semantic (pgvector) + full-text, merged with Reciprocal Rank Fusion
- **Concurrent embedding** — async batched embedding during ingestion
- **Async background jobs** — ARQ workers keep long crawls off the request path
- **Pagination** — `limit` / `offset` on every list endpoint
- **Decoupled render/detect loops** — UI stays at 60fps regardless of model latency
- **Pull-based streaming** — backpressure by construction; no queue can form
- **Client-side frame downscaling** — capped at `STREAM_MAX_FRAME_DIMENSION` before upload

---

## 🤝 Contributing

1. Fork and branch: `git checkout -b feature/your-feature`
2. Run checks: `make check` (and `make vision-test`, `pnpm lint` if touching those)
3. Commit: `git commit -m "feat: your feature"`
4. Push and open a PR

---

## 📄 License

MIT — see LICENSE.

---

**Built with FastAPI, LlamaIndex, ARQ, PostgreSQL + pgvector, NVIDIA LocateAnything, and Next.js 16.**
