# ── Stage 1: dependency build ──────────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /app

# uv — fast installer
RUN pip install uv

# Dependencies pehle copy karo (cache layer — code change pe reinstall nahi hoga)
COPY pyproject.toml ./
# NOTE: sirf core deps install karte hain (CPU image). Local NVIDIA detector
# ke heavy GPU deps (`--extra local`) yahan intentionally include NAHI —
# woh alag GPU image / runtime install ke liye hain.
RUN uv pip install --system --no-cache .

# ── Stage 2: runtime ──────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

WORKDIR /app

# Builder se installed packages copy karo
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Application code
COPY app/ ./app/

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
