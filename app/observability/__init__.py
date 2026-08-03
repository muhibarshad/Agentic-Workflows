"""
Thin settings bridge — re-exports shared platform_observability so existing
`from app.observability import get_tracer` imports keep working.
"""

from platform_observability import (
    BaseErrorTracker,
    BaseTracer,
    get_error_tracker,
    get_tracer,
    reset_observability,
)

__all__ = [
    "BaseErrorTracker",
    "BaseTracer",
    "get_error_tracker",
    "get_tracer",
    "reset_observability",
    "setup_observability",
]


def setup_observability() -> None:
    """Wire shared observability using this service's settings."""
    from app.config import settings
    from platform_observability import setup_observability as _setup

    _setup(
        service_name=settings.otel_service_name,
        environment=settings.app_env,
        debug=settings.debug,
        release=f"{settings.app_name}:{settings.app_env}",
        langfuse_public_key=settings.langfuse_public_key,
        langfuse_secret_key=settings.langfuse_secret_key,
        langfuse_host=settings.langfuse_host,
        sentry_dsn=settings.sentry_dsn,
        sentry_send_default_pii=settings.sentry_send_default_pii,
        enable_sqlalchemy=True,
    )
