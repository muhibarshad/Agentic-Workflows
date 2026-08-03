from __future__ import annotations

import asyncio

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from pydantic import ValidationError as PydanticValidationError

from app.config import settings
from app.core.exceptions import AppException, AuthError
from app.core.logging import get_logger
from app.core.security import (
    mint_stream_ticket,
    new_session_id,
    verify_stream_ticket,
)
from app.dependencies import ApiKey, VisionServiceDep
from app.schemas.stream import (
    ConfigureMessage,
    FrameMessage,
    RequestFrameMessage,
    SessionReadyMessage,
    StreamErrorMessage,
)
from app.streaming.session import StreamSession, limiter

logger = get_logger(__name__)

router = APIRouter(prefix="/api/vision", tags=["Vision"])


# WebSocket close codes — 4000-4999 range application-defined hai.
WS_CLOSE_AUTH_FAILED = 4401
WS_CLOSE_AT_CAPACITY = 4429
WS_CLOSE_IDLE_TIMEOUT = 4408


@router.post(
    "/stream/ticket",
    summary="Mint a short-lived ticket for the live-detection WebSocket",
)
async def create_stream_ticket(_: ApiKey) -> dict:
    """
    Live-detection WS ke liye short-lived signed ticket deta hai.

    Yeh ek NORMAL HTTP endpoint hai jo `X-API-Key` se protected hai, isliye
    isay sirf woh call kar sakta hai jiske paas asli secret ho — yaani
    frontend ka SERVER-side route, browser nahi.

    Signing algorithm ek hi jagah (core/security.py) rehta hai; frontend ko
    HMAC dobara TypeScript mein implement nahi karna parta, aur dono kabhi
    out-of-sync nahi ho sakte.
    """
    ticket, expires_at = mint_stream_ticket()
    return {
        "ticket": ticket,
        "expires_at": expires_at,
        "ttl_s": settings.stream_ticket_ttl_s,
    }


@router.websocket("/stream")
async def stream_detection(
    websocket: WebSocket,
    service: VisionServiceDep,
    ticket: str = Query(
        default="",
        description="Short-lived HMAC ticket from the frontend's server-side route.",
    ),
) -> None:
    """
    Live camera detection ke liye WebSocket endpoint.

    Yeh router jaan-boojh kar "patla" hai — saara pacing/validation logic
    `StreamSession` mein hai. Yahan sirf transport concerns hain: auth,
    capacity, accept/close, aur send/receive loop.

    ── Auth ──────────────────────────────────────────────────────────────
    Browser WS par custom header nahi bhej sakta, isliye `X-API-Key` yahan
    kaam nahi karta. Frontend ka server-side route (jiske paas asli key hai)
    ek 60s ka signed ticket deta hai; hum usay verify karte hain. Key kabhi
    browser tak nahi jati.

    ── Loop ──────────────────────────────────────────────────────────────
    Server-paced pull model: hum tab `request_frame` bhejte hain jab free
    hon. Client turant CURRENT frame bhejta hai. Isliye backend chahe 5s
    le ya 15s, kabhi queue nahi banti aur boxes kabhi stale nahi hote.
    """
    # ── 1. Auth (accept se PEHLE — invalid ticket kabhi connect na ho) ────
    try:
        verify_stream_ticket(ticket)
    except AuthError as exc:
        # Handshake reject. Note: close() before accept() browser ko generic
        # error deta hai, isliye accept karke turant coded close bhejte hain
        # taake client ko asli wajah pata chale (4401 vs 4429 distinguish).
        await websocket.accept()
        await websocket.close(code=WS_CLOSE_AUTH_FAILED, reason=exc.message)
        logger.warning(f"Stream auth rejected: {exc.message}")
        return

    # ── 2. Capacity (ZeroGPU quota guard) ─────────────────────────────────
    if not await limiter.acquire():
        await websocket.accept()
        await websocket.close(
            code=WS_CLOSE_AT_CAPACITY,
            reason=f"Server at capacity ({settings.stream_max_sessions} live sessions)",
        )
        logger.warning("Stream rejected — at capacity")
        return

    # NOTE: service DI se aata hai (VisionServiceDep), direct construct nahi
    # karte — warna FastAPI ke dependency_overrides bypass ho jate aur tests
    # chup-chaap asli provider (network) hit karte.
    session = StreamSession(session_id=new_session_id(), service=service)

    await websocket.accept()
    logger.info(f"[{session.session_id}] stream opened (active={limiter.active})")

    try:
        await _send(
            websocket,
            SessionReadyMessage(
                session_id=session.session_id,
                # Configured provider name — actual provider instantiate nahi
                # karte (woh network connect / model load trigger kar sakta hai).
                provider=settings.vision_detect_provider,
                min_interval_ms=settings.stream_min_interval_ms,
                max_frame_dimension=settings.stream_max_frame_dimension,
            ),
        )
        await _run_loop(websocket, session)

    except WebSocketDisconnect:
        logger.info(f"[{session.session_id}] client disconnected")
    except Exception:
        logger.exception(f"[{session.session_id}] stream crashed")
    finally:
        # Slot hamesha wapas — warna leak hoke service permanently "full" ho jati.
        session.close()
        await limiter.release()
        logger.info(f"[{session.session_id}] stream closed {session.summary()}")


async def _run_loop(websocket: WebSocket, session: StreamSession) -> None:
    """
    Main receive→detect→respond loop.

    Har iteration mein ek client message handle hota hai. Detection ko hum
    `await` karte hain (concurrent nahi chalate) — yehi in-flight guard ka
    natural enforcement hai aur isi se pacing khud-ba-khud sahi rehti hai.
    """
    while True:
        try:
            raw = await asyncio.wait_for(
                websocket.receive_json(),
                timeout=settings.stream_idle_timeout_s,
            )
        except TimeoutError:
            # Client ghayab (tab background, network drop) — slot free karo.
            logger.info(f"[{session.session_id}] idle timeout")
            await websocket.close(
                code=WS_CLOSE_IDLE_TIMEOUT, reason="Idle timeout — no frames received"
            )
            return

        message_type = raw.get("type") if isinstance(raw, dict) else None

        # ── configure: labels set/update ──────────────────────────────────
        if message_type == "configure":
            # Pydantic shape error ya humari apni ValidationError (blank
            # labels) — dono recoverable hain, connection band nahi karte.
            try:
                session.configure(ConfigureMessage.model_validate(raw))
            except (PydanticValidationError, AppException) as exc:
                await _send(websocket, StreamErrorMessage(error=_reason(exc)))
                continue

            # Armed — pehla frame maango, aur loop khud ko sustain karta hai.
            if session.should_request_frame():
                await _send(websocket, RequestFrameMessage())

        # ── frame: detect aur reply ───────────────────────────────────────
        elif message_type == "frame":
            try:
                frame = FrameMessage.model_validate(raw)
            except PydanticValidationError as exc:
                await _send(websocket, StreamErrorMessage(error=_reason(exc)))
                continue

            response = await session.handle_frame(frame)
            if response is not None:
                await _send(websocket, response)

            # Floor lagao, phir agla frame maango — yeh do lines poore
            # pull-based cadence ko drive karti hain.
            if session.should_request_frame():
                await session.pace()
                await _send(websocket, RequestFrameMessage())

        # ── stop: pause (connection khula rehta hai) ──────────────────────
        elif message_type == "stop":
            session.stop()

        else:
            await _send(
                websocket,
                StreamErrorMessage(error=f"Unknown message type: {message_type!r}"),
            )


async def _send(websocket: WebSocket, message) -> None:
    """Pydantic model ko JSON bana ke bhejta hai — har send isi se guzarta hai."""
    await websocket.send_json(message.model_dump(mode="json"))


def _reason(exc: Exception) -> str:
    """Exception se ek chhoti, client-safe error string."""
    if isinstance(exc, PydanticValidationError):
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first.get("loc", ()))
        return f"Invalid message at '{location}': {first.get('msg', 'invalid')}"
    return getattr(exc, "message", None) or str(exc)
