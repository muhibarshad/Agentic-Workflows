from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from platform_observability import get_tracer, setup_observability

from app.config import settings
from app.core.exceptions import AppException
from app.core.logging import get_logger, setup_logging
from app.core.middleware import (
    RequestLoggingMiddleware,
    app_exception_handler,
    unhandled_exception_handler,
)
from app.routers import analyze, describe, detect, health, stream

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    App start/stop lifecycle (main app ke lifespan jaisa).
    Startup: logging + shared observability (Langfuse/Sentry).
    Shutdown: flush Langfuse buffers.
    """
    setup_logging()
    logger.info(f"Starting {settings.app_name} in {settings.app_env} mode")

    setup_observability(
        service_name=settings.otel_service_name,
        environment=settings.app_env,
        debug=settings.debug,
        release=f"{settings.app_name}:{settings.app_env}",
        langfuse_public_key=settings.langfuse_public_key,
        langfuse_secret_key=settings.langfuse_secret_key,
        langfuse_host=settings.langfuse_host,
        sentry_dsn=settings.sentry_dsn,
        sentry_send_default_pii=settings.sentry_send_default_pii,
        enable_sqlalchemy=False,
    )

    # Optional: local detector ko startup pe warm karo (slower boot, lekin
    # pehli detect request fast). Default: lazy (first request pe load).
    if settings.local_detector_warm_start:
        from app.model import is_available

        logger.info("Warm-starting local detector...")
        if is_available():
            logger.info("Local detector ready.")
        else:
            logger.warning(
                "Local detector unavailable — detect will use configured "
                "provider fallback."
            )

    yield

    tracer = get_tracer()
    if tracer is not None:
        try:
            tracer.flush()
            logger.info("Langfuse flushed")
        except Exception:
            logger.exception("Langfuse flush failed during shutdown")

    logger.info("Shutting down vision-service")


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)


# =====================================================
# Middleware
# =====================================================
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)


# =====================================================
# Exception Handlers
# =====================================================
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


# =====================================================
# Routers
# =====================================================
app.include_router(health.router)
app.include_router(describe.router)
app.include_router(analyze.router)
app.include_router(detect.router)
app.include_router(stream.router)
