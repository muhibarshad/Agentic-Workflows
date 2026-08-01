from __future__ import annotations

import base64
import hashlib
import hmac
import time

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


# =====================================================
# Stream tickets (WebSocket auth)
# =====================================================
# PROBLEM: browser ka WebSocket API custom headers set nahi kar sakta, isliye
# live-detection connection par `X-API-Key` bhejna mumkin nahi. Aur VISION_API_KEY
# ko client bundle mein daalna to bilkul galat hai — woh public ho jati.
#
# SOLUTION: frontend ka SERVER-side route (jiske paas key hai) ek short-lived
# signed ticket mint karta hai, aur browser sirf woh ticket query param mein
# bhejta hai: ws://.../api/vision/stream?ticket=<ticket>
#
# Ticket format:  <expiry_unix>.<hex_hmac_sha256(expiry, key)>
#
# Design notes:
#   - Payload sirf expiry hai — ticket khud koi secret leak nahi karta.
#   - HMAC key VISION_API_KEY hi hai, to koi naya secret manage nahi karna.
#   - TTL chhota (default 60s) — leak ho bhi jaye to window minimal.
#   - Verification constant-time (compare_digest), verify_api_key jaisa.
#
# Yeh URL mein ticket rakhne ka trade-off knowingly liya hai (server logs
# mein aa sakta hai) — isi wajah se TTL itna chhota hai. Iska upgrade path
# real JWT hai jab end-user auth aayega.
_TICKET_SEPARATOR = "."


def mint_stream_ticket(ttl_s: int | None = None) -> tuple[str, int]:
    """
    Naya short-lived stream ticket banata hai.

    Returns `(ticket, expires_at_unix)` — caller (frontend ka server route)
    dono client ko de deta hai taake woh expiry se pehle reconnect kar sake.
    """
    ttl = ttl_s if ttl_s is not None else settings.stream_ticket_ttl_s
    expires_at = int(time.time()) + ttl
    return f"{expires_at}{_TICKET_SEPARATOR}{_sign(expires_at)}", expires_at


def verify_stream_ticket(ticket: str | None) -> None:
    """
    Stream ticket verify karta hai — signature valid aur abhi expire na hua ho.
    Fail hone par AuthError (WS handler use 4401 close code mein map karta hai).
    """
    if not ticket:
        raise AuthError("Missing stream ticket — pass it as ?ticket=<...>")

    raw_expiry, _, signature = ticket.partition(_TICKET_SEPARATOR)
    if not signature:
        raise AuthError("Malformed stream ticket")

    try:
        expires_at = int(raw_expiry)
    except ValueError as exc:
        raise AuthError("Malformed stream ticket") from exc

    # Signature pehle check karo, phir expiry. Ulta karne se ek attacker
    # bina valid signature ke expiry-vs-signature error se info nikaal sakta.
    if not hmac.compare_digest(signature, _sign(expires_at)):
        raise AuthError("Invalid stream ticket")

    if time.time() > expires_at:
        raise AuthError("Stream ticket expired — request a fresh one")


def _sign(expires_at: int) -> str:
    """HMAC-SHA256 of the expiry, keyed by the shared vision secret."""
    return hmac.new(
        settings.vision_api_key.encode("utf-8"),
        str(expires_at).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def new_session_id() -> str:
    """
    Ek chhota, URL-safe session identifier — logs/metrics mein ek live
    connection ko trace karne ke liye. Security-sensitive nahi, sirf
    correlation ke liye, lekin phir bhi CSPRNG se banta hai.
    """
    import secrets

    return base64.urlsafe_b64encode(secrets.token_bytes(9)).decode("ascii")
