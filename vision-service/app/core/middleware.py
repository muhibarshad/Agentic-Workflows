import time
from uuid import uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Har incoming request ko log karta hai: method, path, status code,
    aur kitna time laga process hone mein. Response mein X-Request-ID
    header bhi add karta hai taake client apni request ko trace kar sake.

    (Main `app/` service ke RequestLoggingMiddleware jaisa hi — logging
    format dono services mein consistent rakhna intentional hai.)
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid4())[:8]
        start_time = time.perf_counter()

        logger.info(f"[{request_id}] --> {request.method} {request.url.path}")

        response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"[{request_id}] <-- {response.status_code} ({duration_ms:.2f}ms)"
        )

        response.headers["X-Request-ID"] = request_id
        return response


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    Jab bhi koi custom AppException (ya uska koi child, jaise AuthError,
    ValidationError) kahin se raise ho, yeh function usay catch karke
    clean JSON response mein convert karta hai.

    main.py mein register hoga:
        app.add_exception_handler(AppException, app_exception_handler)
    """
    logger.warning(f"AppException: {exc.message} (status={exc.status_code})")

    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.message},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Safety net — koi bhi unexpected error (bug, crash) yahan aakar
    500 response mein convert ho jayega, taake client ko raw Python
    traceback kabhi na dikhe.
    """
    # exc_info=exc — full traceback log karta hai (yeh FastAPI exception
    # handler hai, literal `except` block nahi, isliye exception explicitly
    # pass karte hain).
    logger.error(f"Unhandled exception: {exc}", exc_info=exc)

    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"},
    )
