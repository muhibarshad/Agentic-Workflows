# ── Stage 1: dependency build ──────────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /app

# uv — fast installer (curl se install)
RUN pip install uv

# Dependencies pehle copy karo (cache layer — code change pe reinstall nahi hoga)
COPY packages/platform_observability ./packages/platform_observability
COPY pyproject.toml uv.lock ./
# --no-install-project: only third-party deps here; app code is copied in the
# runtime stage (installing the project itself would need README.md etc.)
RUN uv sync --frozen --no-dev --no-install-project

# ── Stage 2: runtime ──────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

WORKDIR /app

# Builder se sirf installed packages copy karo (build tools nahi)
COPY --from=builder /app/.venv /app/.venv

# Application code
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini ./
RUN /app/.venv/bin/python -c \
    "from sentence_transformers import CrossEncoder; CrossEncoder('BAAI/bge-reranker-base')"

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

# Migrations pehle, phir server — ek hi CMD mein
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]