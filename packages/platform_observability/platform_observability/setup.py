from __future__ import annotations

import logging
import os

from platform_observability.error_tracker import BaseErrorTracker
from platform_observability.tracer import BaseTracer

logger = logging.getLogger(__name__)

_error_tracker: BaseErrorTracker | None = None
_tracer: BaseTracer | None = None


def setup_observability(
    *,
    service_name: str,
    environment: str = "development",
    debug: bool = False,
    release: str | None = None,
    langfuse_public_key: str | None = None,
    langfuse_secret_key: str | None = None,
    langfuse_host: str = "http://localhost:3000",
    sentry_dsn: str | None = None,
    sentry_send_default_pii: bool = False,
    enable_sqlalchemy: bool = False,
) -> None:
    """
    Called once at each service's app startup (lifespan).

    Config is passed explicitly so this package never imports a service's
    `app.config` — main API and vision-service both call this with their
    own settings.
    """
    global _error_tracker, _tracer

    logger.info("Setting up observability tools (service=%s)...", service_name)

    # Must be set BEFORE Langfuse/OTel init — fixes "unknown_service" in UI.
    os.environ.setdefault("OTEL_SERVICE_NAME", service_name)
    logger.debug("OTEL_SERVICE_NAME: %s", os.environ.get("OTEL_SERVICE_NAME"))

    if sentry_dsn:
        logger.info("Initializing Sentry error tracker...")
        from platform_observability.providers.sentry import SentryErrorTracker

        _error_tracker = SentryErrorTracker(
            dsn=sentry_dsn,
            environment=environment,
            debug=debug,
            send_default_pii=sentry_send_default_pii,
            enable_sqlalchemy=enable_sqlalchemy,
        )
        logger.info("Sentry error tracker initialized.")
    else:
        logger.debug("SENTRY_DSN not set — error tracking disabled.")

    if langfuse_public_key and langfuse_secret_key:
        logger.info("Initializing Langfuse tracer...")
        from platform_observability.providers.langfuse import LangfuseTracer

        _tracer = LangfuseTracer(
            public_key=langfuse_public_key,
            secret_key=langfuse_secret_key,
            host=langfuse_host,
            environment=environment,
            release=release or f"{service_name}:{environment}",
        )
        logger.info("Langfuse tracer initialized.")
    else:
        logger.warning("Langfuse config not found — tracing will be disabled.")


def get_error_tracker() -> BaseErrorTracker | None:
    return _error_tracker


def get_tracer() -> BaseTracer | None:
    return _tracer


def reset_observability() -> None:
    """Test helper — clear module singletons between tests."""
    global _error_tracker, _tracer
    _error_tracker = None
    _tracer = None
