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
