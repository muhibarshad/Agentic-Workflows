import sentry_sdk
from sentry_sdk.integrations.asyncio import AsyncioIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration

from platform_observability.error_tracker import BaseErrorTracker


class SentryErrorTracker(BaseErrorTracker):
    """
    Sentry implementation of BaseErrorTracker.
    SQLAlchemy integration is optional — enable for the RAG API, skip for
    services without a DB (e.g. vision-service).
    """

    def __init__(
        self,
        dsn: str,
        environment: str,
        debug: bool = False,
        send_default_pii: bool = False,
        enable_sqlalchemy: bool = False,
    ) -> None:
        integrations: list = [
            FastApiIntegration(transaction_style="endpoint"),
            AsyncioIntegration(),
        ]
        if enable_sqlalchemy:
            from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

            integrations.append(SqlalchemyIntegration())

        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            integrations=integrations,
            traces_sample_rate=1.0 if debug else 0.1,
            send_default_pii=send_default_pii,
        )

    def capture_exception(self, error: Exception) -> None:
        sentry_sdk.capture_exception(error)

    def capture_message(self, message: str, level: str = "info") -> None:
        sentry_sdk.capture_message(message, level=level)
