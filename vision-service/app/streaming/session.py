from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from platform_observability import get_tracer

from app.config import settings
from app.core.exceptions import AppException, ValidationError
from app.core.logging import get_logger
from app.preprocessing.image import LoadedImage, load_from_base64
from app.schemas.stream import (
    ConfigureMessage,
    DetectionsMessage,
    FrameMessage,
    StopMessage,
    StreamErrorMessage,
)
from app.services.vision_service import VisionService

logger = get_logger(__name__)


# =====================================================
# Concurrency guard
# =====================================================
class SessionLimiter:
    """
    Live sessions ki global count cap karta hai.

    Kyun zaroori hai: HF Space ki ZeroGPU quota SHARED aur fair-use hai. Ek
    hi continuous session ~720 calls/hour karti hai. Bina cap ke chaar tabs
    khul jayein to quota minutes mein khatam + baaki sab requests fail.

    asyncio.Semaphore isliye nahi use kiya kyunke humein "block karke wait"
    nahi chahiye — humein turant "nahi, full hai" bata ke reject karna hai,
    warna client silently hang karta rehta.
    """

    def __init__(self, max_sessions: int) -> None:
        self._max = max_sessions
        self._active = 0
        self._lock = asyncio.Lock()

    async def acquire(self) -> bool:
        async with self._lock:
            if self._active >= self._max:
                return False
            self._active += 1
            return True

    async def release(self) -> None:
        async with self._lock:
            self._active = max(0, self._active - 1)

    @property
    def active(self) -> int:
        return self._active


#: Process-wide limiter — router isay module-level singleton ki tarah use karta hai.
limiter = SessionLimiter(settings.stream_max_sessions)


# =====================================================
# Per-connection session
# =====================================================
@dataclass
class StreamSession:
    """
    Ek live-detection connection ka state machine.

    Yeh deliberately WebSocket-agnostic hai: yeh khud kuch send/receive nahi
    karta, sirf "message aaya → yeh reply banao" decide karta hai. Isi wajah
    se iske tests bina kisi socket ke, pure function calls se ho jate hain,
    aur kal agar transport WebRTC ban jaye to yeh class waisi ki waisi chalti hai.

    Router ka kaam sirf transport hai; saara pacing/validation logic yahan.

    Langfuse: ek session-level trace (configure → close). Per-frame detect
    traces nahi — warna live loop dashboard flood kar deta.
    """

    session_id: str
    service: VisionService

    labels: list[str] = field(default_factory=list)
    threshold: float | None = None
    #: Live loop chal raha hai ya paused (labels aane par shuru hota hai).
    running: bool = False
    #: In-flight guard — ek waqt mein sirf ek detection. Yeh us "queue mat
    #: banao" rule ka enforcement hai; agar client protocol tor ke extra
    #: frame bhej de to hum usay chup-chaap drop kar dete hain.
    busy: bool = False

    # ── metrics (HUD + logs) ──────────────────────────────────────────────
    frames_processed: int = 0
    frames_dropped: int = 0
    total_latency_ms: int = 0
    _last_detect_finished_at: float = 0.0
    _last_provider: str | None = None
    _langfuse_trace: Any | None = field(default=None, repr=False)

    # ── Configure ─────────────────────────────────────────────────────────
    def configure(self, msg: ConfigureMessage) -> None:
        """Labels/threshold set karta hai aur loop ko armed kar deta hai."""
        cleaned = [label.strip() for label in msg.labels if label.strip()]
        if not cleaned:
            raise ValidationError("At least one non-empty label is required")

        self.labels = cleaned
        self.threshold = msg.threshold
        self.running = True
        logger.info(f"[{self.session_id}] configured labels={cleaned}")
        self._start_session_trace()

    def stop(self) -> None:
        """Pause — connection khula rehta hai, bas frames maangna band."""
        self.running = False
        logger.info(f"[{self.session_id}] stopped by client")

    def close(self) -> None:
        """Connection ending — end the session-level Langfuse trace if any."""
        self._end_session_trace()

    def _start_session_trace(self) -> None:
        if self._langfuse_trace is not None:
            # Labels update mid-session — leave existing trace open.
            return
        tracer = get_tracer()
        if not tracer:
            return
        try:
            self._langfuse_trace = tracer.start_trace(
                name="vision_live_session",
                input={
                    "labels": self.labels,
                    "threshold": self.threshold,
                    "provider": settings.vision_detect_provider,
                },
                session_id=self.session_id,
            )
        except Exception:
            logger.exception(
                f"[{self.session_id}] failed to start Langfuse live session trace"
            )
            self._langfuse_trace = None

    def _end_session_trace(self) -> None:
        if self._langfuse_trace is None:
            return
        tracer = get_tracer()
        if not tracer:
            self._langfuse_trace = None
            return
        try:
            summary = self.summary()
            if self._last_provider:
                summary["provider"] = self._last_provider
            tracer.end_trace(self._langfuse_trace, output=str(summary))
        except Exception:
            logger.exception(
                f"[{self.session_id}] failed to end Langfuse live session trace"
            )
        finally:
            self._langfuse_trace = None

    # ── Pacing ────────────────────────────────────────────────────────────
    def should_request_frame(self) -> bool:
        """
        Kya abhi client se naya frame maangna chahiye?

        Sirf tab jab: loop chal raha ho, labels set hon, aur koi detection
        already in-flight na ho. Yehi teen conditions poore pull-based
        model ko govern karti hain.
        """
        return self.running and bool(self.labels) and not self.busy

    async def pace(self) -> None:
        """
        Minimum-interval floor lagata hai.

        Agar provider kabhi bohat tez ho jaye (ya fast tier add ho jaye) to
        hum usay unbounded rate se hit na karein — yeh server-side backstop
        hai jo client ki marzi par depend nahi karta.
        """
        min_gap = settings.stream_min_interval_ms / 1000.0
        elapsed = time.monotonic() - self._last_detect_finished_at
        if self._last_detect_finished_at and elapsed < min_gap:
            await asyncio.sleep(min_gap - elapsed)

    # ── Frame handling ────────────────────────────────────────────────────
    async def handle_frame(
        self, msg: FrameMessage
    ) -> DetectionsMessage | StreamErrorMessage | None:
        """
        Ek frame process karta hai aur bhejne wala message return karta hai.

        `None` ka matlab: frame drop hua (in-flight guard), kuch bhejna nahi.
        Errors ko message mein convert karte hain — exception raise karke
        poori session girana galat hoga, ek corrupt frame recoverable hai.
        """
        if self.busy:
            # Protocol ke mutabiq aisa hona nahi chahiye, lekin defensive:
            # stale frame ko silently drop karo, queue mat banao.
            self.frames_dropped += 1
            logger.debug(f"[{self.session_id}] dropped frame {msg.frame_id} (busy)")
            return None

        if not self.labels:
            return StreamErrorMessage(
                error="No labels configured — send a 'configure' message first",
                frame_id=msg.frame_id,
            )

        self.busy = True
        started = time.perf_counter()
        result = None
        try:
            image = self._load_frame(msg.image)
            # enable_trace=False — session-level trace already open; avoid
            # flooding Langfuse with one root trace per live frame.
            result = await self.service.detect(
                image,
                self.labels,
                self.threshold,
                enable_trace=False,
                session_id=self.session_id,
            )
            self._last_provider = result.provider
        except AppException as exc:
            # Known/expected failure (bad image, provider down) — recoverable.
            logger.warning(f"[{self.session_id}] frame {msg.frame_id}: {exc.message}")
            return StreamErrorMessage(error=exc.message, frame_id=msg.frame_id)
        except Exception:
            logger.exception(f"[{self.session_id}] unexpected frame failure")
            return StreamErrorMessage(
                error="Internal error while processing frame", frame_id=msg.frame_id
            )
        finally:
            # busy hamesha clear ho — warna session permanently jam ho jati.
            self.busy = False
            self._last_detect_finished_at = time.monotonic()

        if result is None:
            return StreamErrorMessage(
                error="Internal error while processing frame", frame_id=msg.frame_id
            )

        latency_ms = int((time.perf_counter() - started) * 1000)
        self.frames_processed += 1
        self.total_latency_ms += latency_ms

        return DetectionsMessage(
            frame_id=msg.frame_id,
            detections=result.detections,
            count=result.count,
            provider=result.provider,
            image_size=result.image_size,
            latency_ms=latency_ms,
            captured_at=msg.captured_at,
        )

    def _load_frame(self, image_b64: str) -> LoadedImage:
        """
        Frame decode + validate — wahi `load_from_base64` jo REST path use
        karta hai (single source of truth), plus ek live-specific dimension
        cap. Bara frame bhejne ka koi faida nahi: upload slow, inference slow,
        aur accuracy barhti nahi.
        """
        image = load_from_base64(image_b64)

        max_dim = settings.stream_max_frame_dimension
        if image.width > max_dim or image.height > max_dim:
            raise ValidationError(
                f"Frame {image.width}x{image.height} exceeds live cap of "
                f"{max_dim}px — downscale on the client before sending"
            )
        return image

    # ── Metrics ───────────────────────────────────────────────────────────
    def summary(self) -> dict:
        """Session close par logs ke liye — quota/perf debugging mein kaam aata hai."""
        avg = (
            self.total_latency_ms // self.frames_processed
            if self.frames_processed
            else 0
        )
        return {
            "session_id": self.session_id,
            "frames_processed": self.frames_processed,
            "frames_dropped": self.frames_dropped,
            "avg_latency_ms": avg,
        }


__all__ = [
    "ConfigureMessage",
    "SessionLimiter",
    "StopMessage",
    "StreamSession",
    "limiter",
]
