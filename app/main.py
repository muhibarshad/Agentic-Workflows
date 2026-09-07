from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.core.exceptions import AppException
from app.core.logging import setup_logging, get_logger
from app.core.middleware import (
    RequestLoggingMiddleware,
    ObservabilityMiddleware,
    app_exception_handler,
    unhandled_exception_handler,
)
from app.observability import setup_observability
from app.routers import auth, business, chat, documents
from fastapi.middleware.cors import CORSMiddleware
from app.core.rate_limiter import RateLimitMiddleware

logger = get_logger(__name__)


# routers yahan include karo jaise pehle se tha
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    App start/stop ke waqt chalne wala code.
    Startup: logging setup.
    Shutdown: agar kabhi DB connections manually close karni hon,
    yahan 'yield' ke baad likhi jayengi.
    """
    setup_observability()  #
    setup_logging()
    logger.info(f"Starting {settings.app_name} in {settings.app_env} mode")

    yield

    # Cleanup Langfuse if initialized
    from app.observability import get_tracer

    tracer = get_tracer()
    if hasattr(tracer, "flush"):
        tracer.flush()
        logger.info("Langfuse flushed")

    logger.info("Shutting down application")


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)


# =====================================================
# Middleware
# =====================================================


app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)
app.add_middleware(ObservabilityMiddleware)


# =====================================================
# Exception Handlers
# =====================================================
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


# =====================================================
# Routers
# =====================================================
app.include_router(auth.router)
app.include_router(business.router)
app.include_router(documents.router)
app.include_router(chat.router)


# =====================================================
# Health Check
# =====================================================
@app.get("/health", tags=["System"])
async def health_check():
    """
    Simple endpoint yeh check karne ke liye ke app zinda hai.
    Docker/deployment tools isay use karte hain.
    """
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}
