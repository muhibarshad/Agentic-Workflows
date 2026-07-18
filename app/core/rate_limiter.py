"""
Sliding-window in-memory rate limiter.

Each client IP is allowed a configurable number of requests
within a rolling 60-second window.

Production Notes
----------------
This implementation is suitable for a single FastAPI instance.

When the application is horizontally scaled (multiple API
instances behind a load balancer), replace this middleware with
a Redis-backed implementation (Redis INCR + EXPIRE or
fastapi-limiter).

Configuration:
    RATE_LIMIT_PER_MINUTE=60
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding-window rate limiter.

    Keeps timestamps of recent requests for every client IP.
    Requests older than 60 seconds are discarded.

    Example

        Limit = 5

        10s
        18s
        27s
        39s
        55s

        New request at 58s

        -> 429 Too Many Requests

        New request at 71s

        Old timestamp (10s) expires

        Remaining

        18
        27
        39
        55

        New request allowed.
    """

    WINDOW_SECONDS = 60.0

    def __init__(
        self,
        app,
        requests_per_minute: int | None = None,
    ) -> None:
        super().__init__(app)

        self.requests_per_minute = (
            requests_per_minute
            or settings.rate_limit_per_minute
        )

        # {
        #     "192.168.1.15": deque([
        #         125.33,
        #         132.81,
        #         145.92,
        #     ])
        # }
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self.skip_paths = set(settings.rate_limit_skip_paths)

    async def dispatch(
        self,
        request: Request,
        call_next,
    ) -> Response:

        if request.url.path in self.skip_paths:
            return await call_next(request)

        client_ip = self._get_client_ip(request)

        now = time.monotonic()
        window_start = now - self.WINDOW_SECONDS

        timestamps = self._requests[client_ip]

        # Remove expired timestamps from the front
        while timestamps and timestamps[0] <= window_start:
            timestamps.popleft()

        # Limit exceeded
        if len(timestamps) >= self.requests_per_minute:

            retry_after = max(
                1,
                int(self.WINDOW_SECONDS - (now - timestamps[0])),
            )

            logger.warning(
                "Rate limit exceeded | ip=%s requests=%s limit=%s",
                client_ip,
                len(timestamps),
                self.requests_per_minute,
            )

            return JSONResponse(
                status_code=429,
                content={
                    "error": "Too many requests.",
                    "retry_after_seconds": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(
                        self.requests_per_minute
                    ),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(retry_after),
                },
            )

        # Record current request
        timestamps.append(now)

        response = await call_next(request)

        remaining = (
            self.requests_per_minute - len(timestamps)
        )

        response.headers["X-RateLimit-Limit"] = str(
            self.requests_per_minute
        )

        response.headers["X-RateLimit-Remaining"] = str(
            max(remaining, 0)
        )

        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """
        Return the real client IP.

        Priority

        X-Forwarded-For
            ↓

        request.client.host
            ↓

        unknown
        """

        forwarded = request.headers.get("X-Forwarded-For")

        if forwarded:
            return forwarded.split(",")[0].strip()

        if request.client:
            return request.client.host

        return "unknown"