"""
Trace wrapper for agents, tools and workflow nodes (Phase 10).

Uses the shared platform tracer (Langfuse) when configured; otherwise spans
are recorded in-process (``recent_spans``) and logged. Span attributes are
PII-redacted before leaving the process.
"""

from __future__ import annotations

import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from app.core.logging import get_logger
from app.utils.sanitizers import redact_obj

logger = get_logger(__name__)

recent_spans: deque[dict] = deque(maxlen=500)


@asynccontextmanager
async def span(name: str, kind: str = "internal", **attributes: Any):
    span_id = uuid4().hex[:16]
    record = {
        "span_id": span_id,
        "name": name,
        "kind": kind,
        "attributes": redact_obj(attributes),
        "status": "ok",
    }
    start = time.perf_counter()
    try:
        yield record
    except Exception as exc:
        record["status"] = "error"
        record["error"] = type(exc).__name__
        raise
    finally:
        record["duration_ms"] = round((time.perf_counter() - start) * 1000, 3)
        recent_spans.append(record)
        _export(record)


def _export(record: dict) -> None:
    try:
        from app.observability import get_tracer

        tracer = get_tracer()
        if hasattr(tracer, "event"):
            tracer.event(name=record["name"], metadata=record)  # type: ignore[attr-defined]
    except Exception:  # observability must never break business logic
        pass
    logger.debug(f"span {record['name']} {record['status']} {record['duration_ms']}ms")
