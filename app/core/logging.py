import logging
import sys

from app.config import settings


class PIIRedactionFilter(logging.Filter):
    """Phase 11: redact emails, phones, CNICs, cards and secrets from ALL logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        from app.utils.sanitizers import redact_pii

        try:
            message = record.getMessage()
        except Exception:
            return True
        redacted = redact_pii(message)
        if redacted != message:
            record.msg = redacted
            record.args = None
        return True


def setup_logging() -> None:
    """
    Application ke liye root logger configure karta hai.
    main.py ke start mein ek dafa call hoga.
    """

    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler.addFilter(PIIRedactionFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    # ── Suppress noisy third-party loggers ────────────────────────────────
    # uvicorn.access: per-request lines already handled by our middleware
    _silence("uvicorn.access")

    # sqlalchemy.engine: always WARNING — set DEBUG=true in .env is fine
    # for the app, but we never want raw SQL flooding production/dev logs.
    # If you genuinely need to trace a query, temporarily change WARNING
    # → INFO here and restart, then revert.
    _silence("sqlalchemy.engine")
    _silence("sqlalchemy.engine.Engine")
    _silence("sqlalchemy.pool")


def _silence(name: str, level: int = logging.WARNING) -> None:
    """
    Set a logger to WARNING and stop it from propagating to the root
    logger — this prevents duplicate lines when the root handler would
    also pick up the same record.
    """
    lg = logging.getLogger(name)
    lg.setLevel(level)
    lg.propagate = False  # ← key fix: stops double-printing


def get_logger(name: str) -> logging.Logger:
    """
    Har module apna named logger banayega, taake logs mein pata chale
    ke message kis file se aaya (e.g. 'app.services.auth_service').

    Usage:
        logger = get_logger(__name__)
        logger.info("User created successfully")
    """
    return logging.getLogger(name)
