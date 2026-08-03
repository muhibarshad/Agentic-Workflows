# ── Stage 1: dependency build ──────────────────────────────────────────
# Build context MUST be the repo root (rag-docs-platform/) so the shared
# packages/platform_observability path dep is visible.
#   docker compose: context: .  dockerfile: vision-service/Dockerfile
FROM python:3.13-slim AS builder

WORKDIR /app

RUN pip install uv

COPY packages/platform_observability ./packages/platform_observability
COPY vision-service/pyproject.toml vision-service/uv.lock ./vision-service/

WORKDIR /app/vision-service
# NOTE: sirf core deps (CPU image). Local NVIDIA detector GPU deps
# (`--extra local`) intentionally excluded.
RUN uv sync --frozen --no-dev

# ── Stage 2: runtime ──────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

WORKDIR /app

COPY --from=builder /app/vision-service/.venv /app/.venv
COPY vision-service/app/ ./app/

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
