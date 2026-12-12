import time
from uuid import uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.exceptions import AppException
from app.core.logging import get_logger

from app.observability import get_error_tracker

logger = get_logger(__name__)


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """
    Every request ka latency log hoti hai.
    Agar koi unhandled exception aaye — Sentry ko bhej do.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.perf_counter()

        try:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000

            logger.info(
                "request_completed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2),
                },
            )
            return response

        except Exception as error:
            duration_ms = (time.perf_counter() - start_time) * 1000

            # Sentry ko exception bhejo — agar configured ho
            tracker = get_error_tracker()
            if tracker:
                tracker.capture_exception(error)

            logger.error(
                "request_failed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": round(duration_ms, 2),
                    "error": str(error),
                },
            )
            raise


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Har incoming request ko log karta hai: method, path,
    status code, aur kitna time laga process hone mein.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid4())[:8]
        start_time = time.perf_counter()

        logger.info(f"[{request_id}] --> {request.method} {request.url.path}")

        response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"[{request_id}] <-- {response.status_code} " f"({duration_ms:.2f}ms)"
        )

        response.headers["X-Request-ID"] = request_id
        return response


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    Jab bhi koi custom AppException (ya uska koi child, jaise
    NotFoundError, AuthError) kahin se raise ho, yeh function
    usay catch karke clean JSON response mein convert karta hai.

    main.py mein register hoga:
        app.add_exception_handler(AppException, app_exception_handler)
    """
    logger.warning(f"AppException: {exc.message} (status={exc.status_code})")

    # Sentry ko AppException bhi bhejo
    tracker = get_error_tracker()
    if tracker:
        tracker.capture_exception(exc)

    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.message},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Safety net — koi bhi unexpected error (bug, crash) yahan aakar
    500 response mein convert ho jayega, taake user ko raw Python
    traceback kabhi na dikhe.
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)

    # Sentry ko unhandled exception bhi bhejo
    tracker = get_error_tracker()
    if tracker:
        tracker.capture_exception(exc)

    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"},
    )


# =====================================================
# Phase 11: Tenant isolation + request hardening
# =====================================================

MAX_BODY_BYTES = 2 * 1024 * 1024


class TenantIsolationMiddleware(BaseHTTPMiddleware):
    """
    Defense in depth for multi-tenancy:
      * If a client sends ``X-Workspace-ID`` it MUST match the workspace
        claim inside its JWT — otherwise 403 before any handler runs.
      * Oversized bodies are rejected (413) to limit abuse.
    Repositories still scope every query by workspace_id; this middleware
    makes cross-tenant attempts fail loudly and early.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse(
                status_code=413, content={"error": "Request body too large"}
            )

        requested = request.headers.get("x-workspace-id")
        auth = request.headers.get("authorization", "")
        if requested and auth.lower().startswith("bearer "):
            from jose import JWTError, jwt

            from app.config import settings

            try:
                claims = jwt.decode(
                    auth[7:], settings.secret_key, algorithms=[settings.algorithm]
                )
            except JWTError:
                claims = {}
            token_ws = claims.get("workspace_id")
            if token_ws and token_ws != requested:
                logger.warning("cross_tenant_request_blocked")
                return JSONResponse(
                    status_code=403, content={"error": "Cross-tenant access denied"}
                )
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response
