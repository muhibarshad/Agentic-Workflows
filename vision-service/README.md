# Vision Service

A standalone, production-grade **Vision / VLM microservice** for the RAG Docs Platform.
Provides image **describe**, **analyze** (visual QA), and open-vocabulary **detect**
("locate anything") endpoints behind a provider-abstracted core — mirroring the main
`app/` service's engineering conventions.

## Capabilities

| Endpoint | What it does | Providers |
|----------|--------------|-----------|
| `POST /api/vision/describe` | Natural-language image description (the hook RAG will use to ingest images as text) | `openai` |
| `POST /api/vision/analyze`  | Visual question answering — "what could be happening in this picture?" | `openai` |
| `POST /api/vision/detect`   | Open-vocabulary object detection with bounding boxes | `openai`, `hf_space`, `local` |
| `WS /api/vision/stream`     | **Live camera detection** — continuous frame→boxes loop | same as detect |
| `GET /health`               | Liveness + configuration snapshot | — |

Each vision endpoint has two input paths:
- **`/{op}`** — multipart file upload (Swagger-friendly)
- **`/{op}/json`** — base64 JSON body (API-to-API, e.g. the main app calling this service)

All vision endpoints require the `X-API-Key` header (internal shared secret, `VISION_API_KEY`).

## Detection providers

Three interchangeable backends, selected by `VISION_DETECT_PROVIDER`:

- **`openai`** — GPT-4o vision returns structured JSON bounding boxes. No GPU needed.
- **`hf_space`** — [NVIDIA LocateAnything](https://huggingface.co/spaces/nvidia/LocateAnything)
  running on **NVIDIA's own A100** via its public Hugging Face Space, called through
  `gradio_client`. **Best way to test the real NVIDIA model with no local GPU.** Set an
  `HF_TOKEN` for a better quota (free at https://huggingface.co/settings/tokens). Subject to
  Space uptime + ZeroGPU fair-use quota.
- **`local`** — [NVIDIA LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B)
  **on-device**. Heavy, GPU-oriented. Install with `uv sync --extra local`. If torch/GPU are
  unavailable, the loader degrades gracefully and the service keeps running.

Both NVIDIA backends (`hf_space`, `local`) emit boxes but **no confidence scores**, so
`threshold` is a no-op for them and every detection reports `confidence=1.0`. The `openai`
backend does honor `threshold`. The active provider is reported in every detect response and at
`/health`.

`VISION_DESCRIBE_PROVIDER` / `VISION_ANALYZE_PROVIDER` currently support `openai`.

## Live camera detection (`WS /api/vision/stream`)

Real-time-*feeling* detection on top of a slow backend. Measured latency of the
`hf_space` provider is **~5s per frame** (~0.2 FPS) — so the system deliberately
splits into two loops at different speeds:

- **Render loop (browser, 60fps)** — draws the video and the last known box on a
  canvas overlay. Always smooth, never blocks on the model.
- **Detect loop (server-paced, ~0.2fps)** — re-anchors the box to ground truth.

Boxes are returned as coordinates and drawn **client-side**; the server never burns
rectangles into pixels.

### Pull-based pacing (the core design decision)

The server requests a frame only when it is free. The client captures the *current*
frame at that moment and sends it:

```
client                                    server
  │  ── connect ?ticket=… ────────────▶     │
  │  ◀──────────────── session_ready ──     │
  │  ── configure {labels} ───────────▶     │
  │  ◀──────────────── request_frame ──     │  "I'm free, send one"
  │  ── frame {frame_id, jpeg b64} ───▶     │
  │                                         │  detect() … ~5s
  │  ◀───────────────── detections ────     │
  │  ◀──────────────── request_frame ──     │  loop sustains itself
```

This self-tunes: a faster provider automatically yields a higher rate, a slower one
a lower rate — with **no queue**, no unbounded memory, and no stale boxes. A naive
`setInterval` client against a 5s backend would build a backlog and render boxes
from 40 seconds ago.

An in-flight guard (`StreamSession.busy`) drops any frame that arrives while a
detection is running, so the invariant holds even if a client misbehaves.

### Auth: why not `X-API-Key`

Browsers cannot set custom headers on a WebSocket, and `VISION_API_KEY` must never
reach a client bundle. Instead:

1. The frontend's **server-side** route calls `POST /api/vision/stream/ticket`
   (protected by `X-API-Key`) and gets a short-lived HMAC ticket.
2. The browser connects to `ws://…/api/vision/stream?ticket=<ticket>`.
3. The service verifies it with `hmac.compare_digest`.

The signing algorithm lives only in `core/security.py` — the frontend never
reimplements HMAC, so the two can't drift. TTL is 60s by default because the ticket
does travel in a URL (and may land in access logs). Upgrade path is a real JWT once
end-user auth exists.

### Guardrails

`hf_space` runs on HF's shared ZeroGPU fair-use quota, and continuous streaming
exhausts a free account quickly (~720 calls/hour).

| Setting | Default | Purpose |
|---|---|---|
| `STREAM_MAX_SESSIONS` | 2 | Concurrent live sessions; excess closed with `4429` |
| `STREAM_MIN_INTERVAL_MS` | 500 | Server-side rate floor |
| `STREAM_IDLE_TIMEOUT_S` | 60 | Reclaims slots from vanished clients (`4408`) |
| `STREAM_MAX_FRAME_DIMENSION` | 1280 | Rejects oversized frames; downscale client-side |

Close codes: `4401` auth failed · `4429` at capacity · `4408` idle timeout.

Frame errors (corrupt image, provider outage) are sent as recoverable
`{"type":"error"}` messages — a single bad frame never kills the session.

## Local development

```bash
cd vision-service
cp .env.example .env          # then fill OPENAI_API_KEY + VISION_API_KEY
uv sync                       # core deps only (add --extra local for NVIDIA detector)
uv run uvicorn app.main:app --port 8001 --reload
# open http://localhost:8001/docs
```

Or from the repo root: `make vision`.

## Tests

```bash
cd vision-service
uv run pytest          # fully mocked — no network, no model download
```

## Architecture (mirrors `app/`)

```
routers → services → providers (abstract base + settings-driven factory)
                      └── model/ (NVIDIA LocateAnything loader + inference, lazy singleton)
preprocessing/  → image load/validate/normalize (Pillow)
core/           → logging, exceptions, security (X-API-Key), middleware
config.py       → pydantic-settings (env-aliased, @lru_cache singleton)
```

## Future direction (designed for, not yet built)

- Video / streaming VLM (multi-frame detect) — provider ABCs are frame-agnostic.
- Feeding image descriptions into RAG ingestion — `POST /api/vision/describe/json` is the hook;
  a `VisionClient` stub lives in the main app at `app/vision/client.py`.
- Image chat.
