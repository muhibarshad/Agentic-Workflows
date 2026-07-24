from app.config import settings
from app.core.logging import get_logger
from app.observability.error_tracker import BaseErrorTracker
from app.observability.tracer import BaseTracer

logger = get_logger(__name__)

# Module-level singletons — initialized once at startup
_error_tracker: BaseErrorTracker | None = None
_tracer: BaseTracer | None = None


def setup_observability() -> None:
    """
    Called once at app startup (lifespan).
    Reads config — if DSN missing, tool is silently skipped.
    """
    global _error_tracker, _tracer

    logger.info("Setting up observability tools...")
    
    logger.debug(f"SENTRY_DSN is set: {bool(settings.sentry_dsn)}")
    logger.debug(f"LANGFUSE_PUBLIC_KEY is set: {bool(settings.langfuse_public_key)}")
    logger.debug(f"LANGFUSE_SECRET_KEY is set: {bool(settings.langfuse_secret_key)}")
    logger.debug(f"LANGFUSE_HOST: {settings.langfuse_host}")

    if settings.sentry_dsn:
        logger.info("Initializing Sentry error tracker...")
        from app.observability.providers.sentry import SentryErrorTracker
        _error_tracker = SentryErrorTracker(
            dsn=settings.sentry_dsn,
            environment=settings.app_env,
            debug=settings.debug,
            send_default_pii=settings.sentry_send_default_pii,
        )
        logger.info("Sentry error tracker initialized.")

    if settings.langfuse_public_key and settings.langfuse_secret_key:
        logger.info("Initializing Langfuse tracer...")
        from app.observability.providers.langfuse import LangfuseTracer

        _tracer = LangfuseTracer(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
        logger.info("Langfuse tracer initialized.")
    else:
        logger.warning("Langfuse config not found — tracing will be disabled.")


def get_error_tracker() -> BaseErrorTracker | None:
    return _error_tracker


def get_tracer() -> BaseTracer | None:
    return _tracer
