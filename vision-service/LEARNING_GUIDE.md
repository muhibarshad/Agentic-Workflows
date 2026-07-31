# Vision Service — Step-by-Step Learning Guide

> **How to use this file.** Read the files in the exact order below. The order is
> **bottom-up**: foundations first (no dependencies), then each layer that builds on
> the one before it. By the time you reach the routers and `main.py`, every symbol
> they use will already be familiar.
>
> For each file you get: **what it is**, **why it exists**, **what to look at**, and
> **how it connects to the next file**. Every file here was written from scratch
> (the scaffold was empty) — so "changes I made" = "the entire file".
>
> The whole service mirrors the engineering of the main `app/` service, so learning
> this also reinforces the patterns used across the whole project.

---

## The big picture (read this first)

A **request** flows through the service like this:

```
HTTP request
   │
   ▼
main.py            ← app assembled here (middleware, exception handlers, routers)
   │
   ▼
routers/*.py       ← HTTP layer: parse input (file upload OR base64 JSON), check API key
   │
   ▼
preprocessing/     ← decode + validate + normalize the image (Pillow)
   │
   ▼
services/          ← business logic orchestrator (VisionService)
   │
   ▼
providers/         ← abstract interface → pick a backend:
   │                     • openai   (GPT-4o vision)
   │                     • hf_space (NVIDIA LocateAnything on HF's A100, via gradio_client)
   │                     • local    (NVIDIA LocateAnything-3B on-device → model/)
   │                             │
   │                             ▼
   │                          model/        ← on-device NVIDIA model (loader + inference)
   ▼
schemas/           ← Pydantic response models → JSON back to the client
```

Supporting cast used **everywhere**: `config.py` (settings), `core/` (logging,
exceptions, security, middleware).

**Design rule that explains almost every decision:** *the layer above never knows how
the layer below works.* A router doesn't know if OpenAI or NVIDIA answered. The service
doesn't know about `data:` URLs. This is what makes the future (video/streaming) easy to
add without breaking anything.

---

## PHASE 0 — Foundations (no dependencies, used by everything)

### 1. `app/config.py`
- **What:** All configuration for the service, loaded from environment variables.
- **Why:** One typed, validated place for every setting. Nothing else reads `os.environ`.
- **Look at:**
  - `class Settings(BaseSettings)` — each field has an explicit `alias="ENV_NAME"`.
  - Required fields (`VISION_API_KEY`, `OPENAI_API_KEY`) use `Field(...)` → app refuses
    to start if missing (fail fast).
  - The `vision_*_provider` fields — these drive the factory later (Phase 4).
  - The `local_detector_*` fields — on-device NVIDIA LocateAnything-3B config.
  - The `hf_space_*` + `hf_token` fields — hosted NVIDIA model (HF Space) config.
  - `@lru_cache def get_settings()` + `settings = get_settings()` → one shared instance.
- **Pattern:** identical to main `app/config.py`. Learn it once, applies to both services.
- **Next:** everything imports `settings` from here.

### 2. `app/core/logging.py`
- **What:** Configures the root logger + a `get_logger(__name__)` helper.
- **Why:** Consistent log format across both services; each module logs under its own name.
- **Look at:** `setup_logging()` (called once at startup) and `_silence()` (quiets noisy
  `httpx`/`uvicorn` loggers). Every other file does `logger = get_logger(__name__)`.
- **Next:** used by nearly every file for logging.

### 3. `app/core/exceptions.py`
- **What:** The exception hierarchy: `AppException` (base) + typed children.
- **Why:** Any layer can `raise ValidationError(...)` and the middleware turns it into a
  clean `{"error": "..."}` JSON with the right HTTP status — no `try/except` in routers.
- **Look at:** `AppException.__init__(message, status_code)`. Then the children:
  - `AuthError` → 401 (bad/missing API key)
  - `ValidationError` → 422 (bad image, bad base64)
  - `UnsupportedMediaError` → 415 (not an image)
  - `ExternalServiceError` → 502 (OpenAI / model failed)
- **Next:** raised by preprocessing, security, providers; caught by middleware.

### 4. `app/core/security.py`
- **What:** `verify_api_key(provided_key)` — the auth check.
- **Why:** Internal microservice auth via a shared secret (`X-API-Key`).
- **Look at:** `hmac.compare_digest(...)` — constant-time comparison (timing-attack safe).
  Raises `AuthError` (from file #3) on mismatch/missing.
- **Next:** called by `dependencies.py` (Phase 6).

### 5. `app/core/middleware.py`
- **What:** Request-logging middleware + the two exception handlers.
- **Why:** Cross-cutting concerns in one place.
- **Look at:**
  - `RequestLoggingMiddleware` — logs `--> METHOD /path` and `<-- status (ms)`, adds
    `X-Request-ID`.
  - `app_exception_handler` — catches any `AppException` → JSON `{"error": msg}` + status.
  - `unhandled_exception_handler` — safety net for unexpected crashes → 500 (never leaks a
    Python traceback to the client; logs the full traceback server-side via `exc_info=exc`).
- **Next:** wired into the app in `main.py` (Phase 7).

### 6. `app/core/__init__.py`
- **What:** Empty marker file (makes `core` a package). Nothing to read.

---

## PHASE 1 — Image preprocessing (the input boundary)

### 7. `app/preprocessing/image.py`
- **What:** Turns raw bytes / base64 into a validated, normalized `LoadedImage`.
- **Why:** This is the **single choke point** where all image validation happens. Both
  input paths (file upload and base64 JSON) funnel through here, so security checks live
  in exactly one place.
- **Look at (in order):**
  - `@dataclass LoadedImage` — the object every provider consumes. Note `to_data_url()`:
    it produces the `data:image/png;base64,...` string OpenAI needs.
  - `load_from_bytes()` — the core. Walk its 5 numbered steps: size cap → Pillow decode →
    **sniffed** MIME check (don't trust the client's declared type) → dimension cap →
    RGB normalize.
  - `load_from_base64()` — strips an optional `data:` prefix, base64-decodes, then calls
    `load_from_bytes()`. So base64 path reuses all the validation.
  - `_pillow_format_to_mime()` — unknown formats map to a type that's *not* in the allow
    list → rejected (secure default).
- **Raises:** `ValidationError` / `UnsupportedMediaError` (from Phase 0).
- **Next:** providers take a `LoadedImage`; routers create one.

### 8. `app/preprocessing/__init__.py`
- **What:** Re-exports `LoadedImage`, `load_from_bytes`, `load_from_base64` so callers can
  `from app.preprocessing import ...`. Small, but read it to see the public surface.

---

## PHASE 2 — Provider contracts (the abstraction seam)

### 9. `app/providers/base.py`  ⭐ (most important file for the architecture)
- **What:** The abstract interfaces every provider must implement + the shared `Detection`
  value object.
- **Why:** This is the "seam" that makes providers swappable and the future extensible.
  Everything above depends on **these ABCs**, never on OpenAI or NVIDIA directly.
- **Look at:**
  - `@dataclass Detection` — `label`, `confidence`, `box=[x1,y1,x2,y2]`. Provider-agnostic:
    OpenAI and NVIDIA both normalize their output into this shape.
  - `class VisionLanguageProvider(ABC)` — `describe()` and `analyze()` (image → text).
  - `class ObjectDetectorProvider(ABC)` — `detect()` (image + labels → `list[Detection]`).
  - Read the docstrings' "Future:" notes — they show where video/streaming methods will slot
    in without touching callers.
- **Next:** two concrete implementations follow.

---

## PHASE 3 — The NVIDIA local model (detect backend #2)

> Read this phase before the concrete providers, because `locate_anything.py` uses it.

### 10. `app/model/loader.py`
- **What:** Lazily loads NVIDIA **LocateAnything-3B** once and caches it.
- **Why:** A 3B-param model is expensive to load; do it once per process, never per request.
- **Look at:**
  - `@dataclass LoadedDetector` — bundles model + tokenizer + processor + device.
  - `_resolve_device()` — `"auto"` → CUDA if present, else CPU (with a warning).
  - `@lru_cache(maxsize=1) get_detector()` — the singleton. **Key idea:** graceful
    degradation — if `torch`/`transformers` aren't installed, or the load fails, it returns
    `None` instead of crashing. (Same pattern as the main app's reranker.)
  - `trust_remote_code=True` — required; LocateAnything ships custom modeling code.
  - `is_available()` — used by `/health` and the provider.
- **Next:** `inference.py` uses the loaded bundle.

### 11. `app/model/inference.py`
- **What:** The actual (blocking) inference: prompt → `model.generate()` → parse boxes.
- **Why:** Keeps the heavy ML logic separate from the async provider wrapper.
- **Look at:**
  - `_DETECT_PROMPT` and how labels are joined with `</c>` (exact format from NVIDIA's
    model card).
  - `_generate()` — builds the chat messages, applies the processor, calls `generate()`.
  - `_parse_boxes()` — regex-extracts `<box><x1><y1><x2><y2></box>` tokens. **Important
    detail:** the model outputs coordinates normalized to **[0,1000]**, so we scale by
    `image_width/1000`. It emits **no confidence scores**, so we set `confidence=1.0` and
    `threshold` is a documented no-op for this provider.
- **Next:** wrapped by the local provider.

### 12. `app/model/__init__.py`
- **What:** Re-exports `get_detector`, `is_available`, `run_detection`, `LoadedDetector`.

---

## PHASE 4 — Concrete providers + the factory

> Three detect backends implement the same ABC: `openai` (#13), `local` on-device (#14),
> and `hf_space` hosted-NVIDIA (#14b). The factory (#15) picks one from a setting.

### 13. `app/providers/openai_vision.py`
- **What:** OpenAI-backed provider implementing **both** ABCs (describe/analyze/detect).
- **Why:** The default, no-GPU-needed backend.
- **Look at:**
  - `_get_client()` — a module-level singleton `AsyncOpenAI` (don't rebuild per request).
  - `describe()` / `analyze()` → `_chat()` helper: sends the image as a `data:` URL via
    `image.to_data_url()`.
  - `detect()` — uses **structured output** (`response_format` json_schema) so the model
    returns strict JSON boxes; `_parse_detections()` filters by `threshold` (OpenAI *does*
    give confidences, unlike the local model).
  - Every SDK error is wrapped in `ExternalServiceError` → clean 502.
- **Next:** the local provider, then the factory.

### 14. `app/providers/locate_anything.py`
- **What:** Thin async adapter around the **on-device** NVIDIA model (Phase 3).
- **Why:** Bridges the blocking model into the async world without freezing the server.
- **Look at:**
  - `detect()` gets the singleton via `get_detector()`; if `None` → `ExternalServiceError`.
  - `loop.run_in_executor(None, run_detection, ...)` — runs the blocking GPU work in a
    thread so the event loop stays free (same pattern as the main app's async reranker).
- **Next:** there's a *third* detect provider (HF Space), then the factory.

### 14b. `app/providers/hf_space.py`  ⭐ (test NVIDIA with NO local GPU)
- **What:** Calls **NVIDIA's LocateAnything Hugging Face Space** (runs on NVIDIA's own A100)
  via `gradio_client` — the real NVIDIA model, but the compute happens in the cloud.
- **Why:** Your laptop has no NVIDIA GPU, so this is the practical way to run the actual
  model. Same `ObjectDetectorProvider` contract, so nothing above it changes.
- **Look at:**
  - `@lru_cache _get_client()` — one `gradio_client.Client` connected to the Space.
  - `detect()` → `run_in_executor(...)` — the network call is blocking, so it's offloaded to
    a thread (identical pattern to #14 and the async reranker).
  - `_call_space()` — writes the image to a temp file (`gradio_client` needs a path), then
    `client.predict(...)` with the **exact 12-arg order verified from the Space's `app.py`**
    (`api_name="/run_inference"`). Read the numbered args — they map 1:1 to the Space.
  - `_parse_ref_boxes()` — the Space returns raw text like
    `<ref>sushi</ref><box><240><480><620><940></box>`. This regex-extracts the label **and**
    the box, scaling coords from `[0,1000]` to pixels. No confidence scores (same caveat as
    the on-device model → `confidence=1.0`, `threshold` is a no-op).
  - **Bonus:** the same Space endpoint also supports `input_type="Video"` and task types
    `Pointing`/`OCR`/`GUI` — this is the seam your future CCTV/streaming work will use.
- **Next:** the factory picks between #13, #14, and #14b.

### 15. `app/providers/__init__.py`  ⭐ (the factory)
- **What:** `get_vlm_provider(name)` and `get_detector_provider(name)` — settings-driven
  selection, plus `default_*_provider()` convenience wrappers.
- **Why:** *The one place* that maps a string to a concrete class. `get_detector_provider()`
  now has **three** branches: `"openai"` → #13, `"local"` → #14, `"hf_space"` → #14b.
  Add a new provider = add one branch here; nothing else changes.
- **Look at:** the `@cache` decorators (providers are reused, not rebuilt), and how
  `default_detector_provider()` reads `settings.vision_detect_provider`.
- **Next:** the service calls these `default_*` functions.

---

## PHASE 5 — Schemas (the API contract)

> Small files — read them together. They define request/response JSON shapes.

### 16. `app/schemas/describe.py`
- `DescribeRequest` (base64 `image` + optional `prompt`) and `DescribeResponse`
  (`description`, `provider`, `model`). **This is the endpoint RAG will consume later.**

### 17. `app/schemas/analyze.py`
- `AnalyzeRequest` (`image` + required `question`) and `AnalyzeResponse` (`answer`, ...).
  This is visual Q&A — "what could be happening in this picture?"

### 18. `app/schemas/detect.py`
- `DetectRequest` (`image` + `labels: list[str]` + optional `threshold`), `DetectionOut`
  (one box), `ImageSize`, and `DetectResponse` (list + count + provider + image_size).
- Note the `threshold` field's docstring explains the local-model no-op caveat.

### 19. `app/schemas/__init__.py`
- Re-exports all of the above.

---

## PHASE 6 — Service layer (business logic)

### 20. `app/services/vision_service.py`  ⭐
- **What:** `VisionService` — orchestrates: pick provider → call it → map to a schema.
- **Why:** Routers stay thin; all "what should happen" logic lives here (like the main
  app's `ChatService`/`CrawlService`).
- **Look at:** `describe()`, `analyze()`, `detect()`. Each resolves a provider via the
  factory (#15), calls the ABC method (#9), and returns a Pydantic response (#16–18).
  `detect()` also resolves the effective threshold (request value or config default).
- **Next:** routers call this.

### 21. `app/services/__init__.py`
- Re-exports `VisionService`.

---

## PHASE 7 — HTTP layer (dependencies, routers, app)

### 22. `app/dependencies.py`
- **What:** FastAPI dependency-injection helpers.
- **Why:** Declarative auth + service injection, reused by every route.
- **Look at:**
  - `require_api_key()` — reads the `X-API-Key` header, calls `verify_api_key()` (#4).
  - `ApiKey = Annotated[None, Depends(require_api_key)]` — put this in a route signature and
    it's protected. (Mirrors main app's `CurrentUser`/`DbSession` aliases.)
  - `VisionServiceDep` — injects a `VisionService`; overridable in tests.

### 23–25. `app/routers/describe.py`, `analyze.py`, `detect.py`
- **What:** The actual endpoints. Read `describe.py` fully, then skim the other two — they
  follow the identical shape.
- **Why:** Each capability exposes **two** input paths:
  - `POST /api/vision/{op}` — **multipart file upload** (great for Swagger/browser).
  - `POST /api/vision/{op}/json` — **base64 JSON** (great for app-to-app calls).
- **Look at:** how each handler (a) declares `_: ApiKey` to enforce auth, (b) builds a
  `LoadedImage` via `load_from_bytes`/`load_from_base64` (#7), (c) delegates to
  `service.<method>()`. The router does *no* business logic. In `detect.py`, note the
  multipart `labels` is a repeated form field → `list[str]`.

### 26. `app/routers/health.py`
- **What:** `GET /health` — liveness + which providers/models are configured. **No auth.**
- **Look at:** the docstring explaining why it does *not* probe the local model (that would
  load 3B weights and make health checks slow).

### 27. `app/routers/__init__.py`
- Imports the four router modules so `main.py` can include them.

### 28. `app/main.py`  ⭐ (the assembly point — read last)
- **What:** Creates the `FastAPI` app and wires everything together.
- **Look at (top to bottom):**
  - `lifespan()` — startup: `setup_logging()`, optional Sentry init, optional local-model
    warm-start (from `settings.local_detector_warm_start`).
  - `app.add_middleware(...)` — request logging + CORS.
  - `app.add_exception_handler(...)` — registers the two handlers from #5. **This is what
    turns a raised `ValidationError` anywhere into a clean JSON response.**
  - `app.include_router(...)` — mounts health + the three vision routers.
- **Now you've seen the whole request path end-to-end.**

---

## PHASE 8 — Tests (proof it works, and a spec of behavior)

> Tests are the fastest way to *see* how each piece is meant to be used. All mocked —
> no network, no GPU, no model download.

### 29. `tests/conftest.py`
- Shared fixtures. **Look at:**
  - The `os.environ.setdefault(...)` before importing the app — makes tests independent of
    your real `.env`.
  - `FakeVisionService` — subclasses the real service to bypass OpenAI/GPU. Injected via
    `app.dependency_overrides[get_vision_service]`. (Auth is *not* overridden — we test the
    real `X-API-Key` check.)
  - `png_bytes` / `png_base64` — a tiny in-memory 4×4 image.

### 30–33. `tests/test_health.py`, `test_describe.py`, `test_analyze.py`, `test_detect.py`
- Endpoint tests. Read `test_describe.py` closely: it checks auth (401 without/with wrong
  key), the base64 path, the multipart path, and validation errors (415/422). The others
  follow the same shape.

### 34. `tests/test_preprocessing.py`
- Unit tests for the image loader (#7): empty payload, non-image, oversize dimension,
  data-URL round-trip, bad base64. This is where the security caps are proven.

### 35. `tests/test_providers.py`
- Pure-function unit tests (no model, no network): OpenAI's `_parse_detections()` threshold
  filtering, the on-device model's `_parse_boxes()` coordinate scaling ([0,1000] → pixels),
  and the HF Space's `_parse_ref_boxes()` / `_extract_raw_text()` (parsing
  `<ref>label</ref><box>..</box>` and handling the Space's `success:false` error shape).

---

## PHASE 9 — Packaging & integration (how it runs and connects)

### 36. `pyproject.toml`
- Dependencies. **Look at:** core deps (fastapi, openai, pillow, python-multipart,
  **gradio-client** for the HF Space provider) vs the **optional**
  `[project.optional-dependencies] local` group (torch, transformers==4.57.1, …) — the heavy
  on-device NVIDIA deps only install with `uv sync --extra local`. Note `gradio-client` is
  *core* (lightweight, no torch) so the `hf_space` provider works out of the box.

### 37. `.env.example`  /  ### 38. `.env`
- `.env.example` is the committed template (safe placeholders). `.env` is your real local
  config (gitignored). Read `.env.example` to see every knob with an explanation.

### 39. `Dockerfile`
- Two-stage build, CPU-only by default (no NVIDIA deps baked in). Read the comment
  explaining why `--extra local` is excluded from the image.

### 40. `README.md`
- The user-facing overview: capability table, provider explanation, run/test commands,
  architecture diagram, and the "future direction" section.

---

## PHASE 10 — Wiring into the main project

> These are edits **outside** `vision-service/` that connect it to the rest of the repo.

### 41. `app/config.py` (main app — 2 fields added)
- Added `vision_service_url` and `vision_api_key` so the main app knows where the vision
  service is and how to authenticate to it.

### 42–43. `app/vision/__init__.py`, `app/vision/client.py`  (main app — NEW)
- **What:** `VisionClient` — a typed `httpx` client the main app will use to call the
  vision service.
- **Status:** **interface stub — not called by RAG yet.** It's here so the future
  (image → RAG ingestion, image chat) is a small step, not a rebuild.
- **Look at:** `describe_image()`, `analyze_image()`, `detect()` — each base64-encodes the
  image, POSTs to the `/json` endpoints, and sends the `X-API-Key`. Errors wrap into
  `VisionServiceError` (an `ExternalServiceError`). `get_vision_client()` is the singleton.

### 44. `docker-compose.yml` (root — service added)
- Added a `vision-service` service (build `./vision-service`, port `8001:8001`,
  `profiles: [app]`). Read the comment about GPU vs CPU images.

### 45. `Makefile` (root — targets added)
- `make vision` → runs the service on port 8001 with reload.
- `make vision-test` → runs the mocked test suite.

---

## Suggested reading sessions (if you want to split it up)

1. **Session A — foundations:** files 1–8 (config, core, preprocessing). After this you
   understand settings, errors, auth, logging, and image validation.
2. **Session B — the abstraction:** files 9–15 (base ABCs → on-device NVIDIA model →
   the 3 providers incl. `hf_space` #14b → factory). This is the architectural heart.
3. **Session C — the stack:** files 16–28 (schemas → service → dependencies → routers →
   main). Now you can trace a full request.
4. **Session D — proof & packaging:** files 29–45 (tests, packaging, integration).

## The 5 patterns to take away
1. **Abstract base + factory + singleton** — `providers/base.py` + `providers/__init__.py`.
   Swap implementations by changing one env var. (Same as main app's LLM/tracer/vectorstore.)
2. **Single validation choke point** — all images go through `preprocessing/image.py`.
3. **Graceful degradation** — `model/loader.py` returns `None` instead of crashing when
   heavy deps/GPU are missing.
4. **Thin routers, fat service** — HTTP parsing in routers, logic in `VisionService`.
5. **Raise-and-forget errors** — raise a typed `AppException` anywhere; middleware formats it.

---

## RUN IT — test the real NVIDIA model with no local GPU (`hf_space`)

Your laptop has no NVIDIA GPU, so the `hf_space` provider runs the **real** NVIDIA
LocateAnything model on Hugging Face's A100 and returns boxes to you. It's already the
default in `.env` (`VISION_DETECT_PROVIDER=hf_space`).

**Step 1 — (optional but recommended) add a free HF token** for a better quota.
Get one at https://huggingface.co/settings/tokens, then put it in `vision-service/.env`:
```
HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxx
```

**Step 2 — start the service** (from the repo root):
```bash
make vision
# → http://localhost:8001/docs
```

**Step 3 — confirm the provider is active:**
```bash
curl -s http://localhost:8001/health | python3 -m json.tool
# "providers": { ..., "detect": "hf_space" }
```

**Step 4 — locate anything in an image** (put any image at `/tmp/test.jpg`):
```bash
curl -s -X POST http://localhost:8001/api/vision/detect \
  -H "X-API-Key: dev-vision-secret-change-me" \
  -F "file=@/tmp/test.jpg" \
  -F "labels=person" \
  -F "labels=laptop" \
  -F "labels=car" | python3 -m json.tool
```
You'll get back `detections` with `box: [x1,y1,x2,y2]` pixel coords, `provider: "hf_space"`.
(First call is slow — it connects to the Space and waits for the GPU queue. `confidence` is
always `1.0` because the NVIDIA model doesn't emit scores.)

**Or use Swagger** at `/docs`: click **Authorize** → paste `dev-vision-secret-change-me` →
open `POST /api/vision/detect` → upload image + add labels → Execute.

### Switching backends later (one env var, no code change)
| Want | Set in `.env` | Needs |
|------|---------------|-------|
| Real NVIDIA model, no GPU | `VISION_DETECT_PROVIDER=hf_space` | `HF_TOKEN` (recommended) |
| GPT-4o detection | `VISION_DETECT_PROVIDER=openai` | `OPENAI_API_KEY` |
| NVIDIA model on-device | `VISION_DETECT_PROVIDER=local` | NVIDIA GPU + `uv sync --extra local` |

### If `hf_space` errors
- **Connection / 404 on connect** → the Space may be sleeping or moved; open
  https://huggingface.co/spaces/nvidia/LocateAnything in a browser to wake it, then retry.
- **Quota / rate-limit** → add `HF_TOKEN`, or wait (ZeroGPU is fair-use).
- The service never crashes on these — you get a clean `502 {"error": "..."}` and can switch
  to `VISION_DETECT_PROVIDER=openai` instantly.
