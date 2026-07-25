import logging
import sys

from app.config import settings


def setup_logging() -> None:
    """
    Vision-service ke liye root logger configure karta hai.
    main.py ke lifespan startup mein ek dafa call hoga.

    Note: yeh main `app/` service ke logging setup jaisa hi hai — dono
    services ka log format identical rakhna intentional hai, taake
    aggregated logs (Docker/observability) mein ek jaisa dikhe.
    """

    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    # ── Suppress noisy third-party loggers ────────────────────────────────
    # uvicorn.access: per-request lines already handled by our middleware
    _silence("uvicorn.access")

    # httpx/openai: har API call pe INFO lines flood karti hain — production
    # logs saaf rakhne ke liye WARNING pe rakho.
    _silence("httpx")
    _silence("httpcore")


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
    ke message kis file se aaya (e.g. 'app.services.vision_service').

    Usage:
        logger = get_logger(__name__)
        logger.info("Image described successfully")
    """
    return logging.getLogger(name)
