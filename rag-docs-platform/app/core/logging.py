import logging
import sys

from app.config import settings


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

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    # Third-party libraries ka noise kam karne ke liye
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.debug else logging.WARNING
    )


def get_logger(name: str) -> logging.Logger:
    """
    Har module apna named logger banayega, taake logs mein pata chale
    ke message kis file se aaya (e.g. 'app.services.auth_service').

    Usage:
        logger = get_logger(__name__)
        logger.info("User created successfully")
    """
    return logging.getLogger(name)
