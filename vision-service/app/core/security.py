import hmac

from app.config import settings
from app.core.exceptions import AuthError


def verify_api_key(provided_key: str | None) -> None:
    """
    Incoming request ke X-API-Key header ko configured secret se match
    karta hai. Match na ho to AuthError raise hota hai.

    Security note: normal `==` comparison timing-attack ke liye vulnerable
    hoti hai (early-exit on first mismatched char). `hmac.compare_digest`
    constant-time comparison karti hai — chahe key kitni bhi galat ho,
    same time leti hai. Internal service ke liye bhi yeh best practice hai.
    """
    expected = settings.vision_api_key

    if not provided_key:
        raise AuthError("Missing API key — send it in the 'X-API-Key' header")

    if not hmac.compare_digest(provided_key, expected):
        raise AuthError("Invalid API key")
