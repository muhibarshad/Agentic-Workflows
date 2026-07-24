import sentry_sdk
from sentry_sdk.integrations.asyncio import AsyncioIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from app.observability.error_tracker import BaseErrorTracker


class SentryErrorTracker(BaseErrorTracker):
    """
    Sentry implementation of BaseErrorTracker.
    FastAPI + SQLAlchemy + asyncio integrations auto-capture errors.
    To swap to Datadog: create DatadogErrorTracker(BaseErrorTracker)
    and change setup.py — nothing else in the app changes.
    """

    def __init__(
        self,
        dsn: str,
        environment: str,
        debug: bool = False,
        send_default_pii: bool = False,
    ) -> None:
        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            integrations=[
                # Auto-captures FastAPI route exceptions
                FastApiIntegration(transaction_style="endpoint"),
                # Auto-captures SQLAlchemy query errors
                SqlalchemyIntegration(),
                # Auto-captures async task failures
                AsyncioIntegration(),
            ],
            # 10% of requests traced in production, 100% in debug
            traces_sample_rate=1.0 if debug else 0.1,
            # Send user PII (emails, IPs) to Sentry if configured
            send_default_pii=send_default_pii,
        )

    def capture_exception(self, error: Exception) -> None:
        sentry_sdk.capture_exception(error)

    def capture_message(self, message: str, level: str = "info") -> None:
        sentry_sdk.capture_message(message, level=level)
