from app.config import settings
from app.observability.error_tracker import BaseErrorTracker
from app.observability.tracer import BaseTracer

# Module-level singletons — initialized once at startup
_error_tracker: BaseErrorTracker | None = None
_tracer: BaseTracer | None = None


def setup_observability() -> None:
    """
    Called once at app startup (lifespan).
    Reads config — if DSN missing, tool is silently skipped.
    """
    global _error_tracker, _tracer

    if settings.sentry_dsn:
        from app.observability.providers.sentry import SentryErrorTracker
        _error_tracker = SentryErrorTracker(
            dsn=settings.sentry_dsn,
            environment=settings.app_env,
            debug=settings.debug,
            send_default_pii=settings.sentry_send_default_pii,
        )

    if settings.langfuse_public_key and settings.langfuse_secret_key:
        from app.observability.providers.langfuse import LangfuseTracer

        _tracer = LangfuseTracer(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )


def get_error_tracker() -> BaseErrorTracker | None:
    return _error_tracker


def get_tracer() -> BaseTracer | None:
    return _tracer
