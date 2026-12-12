from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.core.exceptions import AppException
from app.core.logging import setup_logging, get_logger
from app.core.middleware import (
    RequestLoggingMiddleware,
    ObservabilityMiddleware,
    TenantIsolationMiddleware,
    app_exception_handler,
    unhandled_exception_handler,
)
from app.observability import setup_observability
from app.routers import (
    a2a,
    analytics,
    approvals,
    auth,
    business,
    campaigns,
    chat,
    customers,
    documents,
    goals,
    governance,
    knowledge,
    leads,
    mcp,
    memory,
    onboarding,
    products,
    security,
    support,
    workflows,
)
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
    description=(
        "AetherOS — Agentic Business Operating System. Multi-tenant business data, "
        "goal planning, durable agent workflows, MCP tools, human-in-the-loop approvals, "
        "memory, evaluations and A2A. Runs fully offline (no external AI API required)."
    ),
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
)


# =====================================================
# Middleware
# =====================================================


app.add_middleware(TenantIsolationMiddleware)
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

# AetherOS
app.include_router(onboarding.router)
app.include_router(products.router)
app.include_router(customers.router)
app.include_router(knowledge.router)
app.include_router(goals.router)
app.include_router(workflows.router)
app.include_router(campaigns.router)
app.include_router(leads.router)
app.include_router(support.router)
app.include_router(approvals.router)
app.include_router(memory.router)
app.include_router(analytics.router)
app.include_router(governance.router)
app.include_router(security.router)
app.include_router(mcp.router)
app.include_router(a2a.router)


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
