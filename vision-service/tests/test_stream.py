from __future__ import annotations

import asyncio

import pytest

from app.core.security import mint_stream_ticket
from app.schemas.stream import ConfigureMessage, FrameMessage
from app.streaming.session import SessionLimiter, StreamSession
from tests.conftest import FakeVisionService

# NOTE: koi network / GPU / real WebSocket server nahi. Session logic pure
# function calls se test hota hai; router transport TestClient se.


# =====================================================
# Ticket auth
# =====================================================
def test_ticket_roundtrip():
    from app.core.security import verify_stream_ticket

    ticket, expires_at = mint_stream_ticket(ttl_s=60)
    verify_stream_ticket(ticket)  # koi exception nahi
    assert expires_at > 0


def test_expired_ticket_rejected():
    from app.core.exceptions import AuthError
    from app.core.security import verify_stream_ticket

    ticket, _ = mint_stream_ticket(ttl_s=-1)  # already expired
    with pytest.raises(AuthError, match="expired"):
        verify_stream_ticket(ticket)


def test_tampered_ticket_rejected():
    from app.core.exceptions import AuthError
    from app.core.security import verify_stream_ticket

    ticket, _ = mint_stream_ticket(ttl_s=60)
    expiry, _, signature = ticket.partition(".")
    # Expiry ko aage barha do lekin signature purani rakho — forgery attempt.
    forged = f"{int(expiry) + 99999}.{signature}"

    with pytest.raises(AuthError, match="Invalid"):
        verify_stream_ticket(forged)


@pytest.mark.parametrize("bad", ["", "garbage", "nodot", "abc.def"])
def test_malformed_tickets_rejected(bad):
    from app.core.exceptions import AuthError
    from app.core.security import verify_stream_ticket

    with pytest.raises(AuthError):
        verify_stream_ticket(bad)


def test_ticket_endpoint_requires_api_key(client):
    assert client.post("/api/vision/stream/ticket").status_code == 401


def test_ticket_endpoint_mints(client, auth_headers):
    resp = client.post("/api/vision/stream/ticket", headers=auth_headers)
    assert resp.status_code == 200
    assert "." in resp.json()["ticket"]


# =====================================================
# Session limiter
# =====================================================
async def test_limiter_caps_sessions():
    limiter = SessionLimiter(max_sessions=2)

    assert await limiter.acquire() is True
    assert await limiter.acquire() is True
    assert await limiter.acquire() is False  # full
    assert limiter.active == 2

    await limiter.release()
    assert await limiter.acquire() is True


async def test_limiter_release_never_goes_negative():
    limiter = SessionLimiter(max_sessions=1)
    await limiter.release()
    await limiter.release()
    assert limiter.active == 0


# =====================================================
# Session state machine
# =====================================================
@pytest.fixture
def session() -> StreamSession:
    return StreamSession(session_id="test-sess", service=FakeVisionService())


def test_not_armed_until_configured(session):
    assert session.should_request_frame() is False

    session.configure(ConfigureMessage(labels=["my phone"]))
    assert session.should_request_frame() is True
    assert session.labels == ["my phone"]


def test_configure_strips_and_rejects_blank_labels(session):
    from app.core.exceptions import ValidationError

    session.configure(ConfigureMessage(labels=["  my phone  "]))
    assert session.labels == ["my phone"]

    with pytest.raises(ValidationError):
        session.configure(ConfigureMessage(labels=["   "]))


def test_stop_disarms(session):
    session.configure(ConfigureMessage(labels=["cup"]))
    session.stop()
    assert session.should_request_frame() is False


async def test_frame_returns_detections(session, png_base64):
    session.configure(ConfigureMessage(labels=["person"]))

    result = await session.handle_frame(
        FrameMessage(frame_id=7, image=png_base64, captured_at=1234)
    )

    # frame_id + captured_at ka round-trip = staleness rendering ki buniyad.
    assert result.type == "detections"
    assert result.frame_id == 7
    assert result.captured_at == 1234
    assert result.count == 1
    assert result.detections[0].label == "person"
    assert result.latency_ms >= 0
    assert session.frames_processed == 1


async def test_frame_without_labels_errors(session, png_base64):
    result = await session.handle_frame(FrameMessage(frame_id=1, image=png_base64))
    assert result.type == "error"
    assert "configure" in result.error


async def test_busy_session_drops_frame(session, png_base64):
    """In-flight guard: yehi woh cheez hai jo queue banne se rokti hai."""
    session.configure(ConfigureMessage(labels=["person"]))
    session.busy = True

    result = await session.handle_frame(FrameMessage(frame_id=2, image=png_base64))

    assert result is None  # drop — kuch bheja nahi jata
    assert session.frames_dropped == 1
    assert session.frames_processed == 0


async def test_concurrent_frames_only_one_processed(session, png_base64):
    """
    Do frames ek saath aayein to sirf ek process ho — asli "no queue"
    invariant. Slow provider simulate karte hain taake overlap guaranteed ho.
    """
    session.configure(ConfigureMessage(labels=["person"]))

    original = session.service.detect

    async def slow_detect(image, labels, threshold=None, **kwargs):
        await asyncio.sleep(0.05)
        return await original(image, labels, threshold, **kwargs)

    session.service.detect = slow_detect

    results = await asyncio.gather(
        session.handle_frame(FrameMessage(frame_id=1, image=png_base64)),
        session.handle_frame(FrameMessage(frame_id=2, image=png_base64)),
    )

    assert sum(r is not None for r in results) == 1
    assert session.frames_processed == 1
    assert session.frames_dropped == 1


async def test_busy_cleared_after_provider_failure(session, png_base64):
    """
    Provider fail ho to bhi `busy` clear hona chahiye — warna session
    permanently jam ho jati aur user ko dobara kabhi box na milta.
    """
    from app.core.exceptions import ExternalServiceError

    session.configure(ConfigureMessage(labels=["person"]))

    async def failing_detect(image, labels, threshold=None, **kwargs):
        raise ExternalServiceError("HF Space is down")

    session.service.detect = failing_detect

    result = await session.handle_frame(FrameMessage(frame_id=1, image=png_base64))

    assert result.type == "error"
    assert result.fatal is False  # recoverable — session zinda rehti hai
    assert session.busy is False
    assert session.should_request_frame() is True


async def test_corrupt_frame_is_recoverable(session):
    session.configure(ConfigureMessage(labels=["person"]))

    result = await session.handle_frame(
        FrameMessage(frame_id=1, image="!!!not-base64!!!")
    )

    assert result.type == "error"
    assert session.busy is False


async def test_oversized_frame_rejected(session):
    """Live dimension cap — client ko downscale karna chahiye."""
    import base64
    from io import BytesIO

    from PIL import Image

    from app.config import settings

    buf = BytesIO()
    oversized = settings.stream_max_frame_dimension + 10
    Image.new("RGB", (oversized, 10), color=(0, 255, 0)).save(buf, format="PNG")

    session.configure(ConfigureMessage(labels=["person"]))
    result = await session.handle_frame(
        FrameMessage(
            frame_id=1, image=base64.b64encode(buf.getvalue()).decode("ascii")
        )
    )

    assert result.type == "error"
    assert "exceeds live cap" in result.error


def test_summary_reports_metrics(session):
    session.frames_processed = 4
    session.frames_dropped = 2
    session.total_latency_ms = 20_000

    assert session.summary() == {
        "session_id": "test-sess",
        "frames_processed": 4,
        "frames_dropped": 2,
        "avg_latency_ms": 5000,
    }


# =====================================================
# WebSocket transport (end-to-end through the router)
# =====================================================
def _ticket() -> str:
    return mint_stream_ticket(ttl_s=60)[0]


def test_ws_rejects_missing_ticket(client):
    from starlette.websockets import WebSocketDisconnect

    with (
        pytest.raises(WebSocketDisconnect) as exc,
        client.websocket_connect("/api/vision/stream") as ws,
    ):
        ws.receive_json()

    assert exc.value.code == 4401


def test_ws_full_detection_cycle(client, png_base64):
    """
    Poora pull-based loop: ready → configure → request_frame → frame →
    detections → request_frame. Yeh protocol ka contract test hai.
    """
    with client.websocket_connect(f"/api/vision/stream?ticket={_ticket()}") as ws:
        from app.config import settings

        ready = ws.receive_json()
        assert ready["type"] == "session_ready"
        # Configured provider report hota hai (instantiate kiye baghair).
        assert ready["provider"] == settings.vision_detect_provider

        ws.send_json({"type": "configure", "labels": ["my phone"]})

        # Server khud frame maangta hai — client apni marzi se nahi bhejta.
        assert ws.receive_json()["type"] == "request_frame"

        ws.send_json({"type": "frame", "frame_id": 1, "image": png_base64})

        detections = ws.receive_json()
        assert detections["type"] == "detections"
        assert detections["frame_id"] == 1
        assert detections["detections"][0]["label"] == "my phone"

        # Loop khud ko sustain karta hai.
        assert ws.receive_json()["type"] == "request_frame"


def test_ws_stop_halts_frame_requests(client, png_base64):
    with client.websocket_connect(f"/api/vision/stream?ticket={_ticket()}") as ws:
        ws.receive_json()  # session_ready
        ws.send_json({"type": "configure", "labels": ["cup"]})
        ws.receive_json()  # request_frame

        ws.send_json({"type": "stop"})
        ws.send_json({"type": "frame", "frame_id": 1, "image": png_base64})

        # Detections to milti hain, lekin agla request_frame NAHI — paused.
        assert ws.receive_json()["type"] == "detections"

        ws.send_json({"type": "configure", "labels": ["cup"]})
        assert ws.receive_json()["type"] == "request_frame"  # resumed


def test_ws_unknown_message_type(client):
    with client.websocket_connect(f"/api/vision/stream?ticket={_ticket()}") as ws:
        ws.receive_json()
        ws.send_json({"type": "nonsense"})

        error = ws.receive_json()
        assert error["type"] == "error"
        assert "Unknown message type" in error["error"]


def test_ws_invalid_configure_is_recoverable(client, png_base64):
    with client.websocket_connect(f"/api/vision/stream?ticket={_ticket()}") as ws:
        ws.receive_json()

        ws.send_json({"type": "configure", "labels": []})  # min_length=1
        assert ws.receive_json()["type"] == "error"

        # Connection zinda — valid configure abhi bhi chalta hai.
        ws.send_json({"type": "configure", "labels": ["dog"]})
        assert ws.receive_json()["type"] == "request_frame"


def test_ws_labels_can_change_mid_session(client, png_base64):
    """User prompt badle to reconnect nahi karna parta."""
    with client.websocket_connect(f"/api/vision/stream?ticket={_ticket()}") as ws:
        ws.receive_json()
        ws.send_json({"type": "configure", "labels": ["cup"]})
        ws.receive_json()

        ws.send_json({"type": "configure", "labels": ["keyboard"]})
        ws.receive_json()

        ws.send_json({"type": "frame", "frame_id": 1, "image": png_base64})
        assert ws.receive_json()["detections"][0]["label"] == "keyboard"
