from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.detect import DetectionOut, ImageSize

# =====================================================
# Live detection WebSocket protocol
# =====================================================
# Yeh file protocol ka SINGLE SOURCE OF TRUTH hai. Frontend ka zod schema
# (features/vision/lib/protocol.ts) isi ka mirror hai — dono kabhi drift na
# karein, isliye har message ka `type` literal aur field names yahin fix hain.
#
# ── Flow (pull-based, server-paced) ──────────────────────────────────────
#
#   client                                   server
#     │  ──── connect ?ticket=… ───────────▶   │
#     │  ◀─────────────────── SessionReady ─   │
#     │  ──── ConfigureMessage {labels} ───▶   │
#     │  ◀─────────────────── RequestFrame ─   │  "main free hoon, frame do"
#     │  ──── FrameMessage {jpeg b64} ─────▶   │
#     │                                        │  detect() … ~5s
#     │  ◀───────────────────  Detections ──   │
#     │  ◀─────────────────── RequestFrame ─   │  agla frame maango
#     │              …loop…                    │
#
# Server frame TAB maangta hai jab woh idle ho. Client sirf tab bhejta hai
# jab maanga jaye. Isi wajah se queue banti hi nahi — yeh is pure design ka
# sabse ahem hissa hai (warna 5s backend ke saath 40s purane boxes milte).


# =====================================================
# Client → Server
# =====================================================
class ConfigureMessage(BaseModel):
    """
    Detection labels set/update karta hai — user ka "prompt". Live session
    ke beech mein bhi bheja ja sakta hai (user prompt badal de to naye labels
    agle frame se effective ho jate hain, reconnect ki zaroorat nahi).
    """

    type: Literal["configure"] = "configure"
    labels: list[str] = Field(
        ...,
        min_length=1,
        max_length=10,  # har label prompt ko lamba karta hai → slower inference
        description="Open-vocabulary labels to locate, e.g. ['my phone'].",
    )
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class FrameMessage(BaseModel):
    """
    Ek camera frame. Client ise SIRF `request_frame` ke jawab mein bhejta hai.

    `frame_id` client-side monotonic counter hai aur response mein wapas
    aata hai — isi se UI jaanti hai ke box kis frame ka hai aur kitna purana
    hai (staleness rendering).
    """

    type: Literal["frame"] = "frame"
    frame_id: int = Field(..., ge=0)
    image: str = Field(
        ...,
        description="Base64 JPEG (plain ya data-URL) — canvas.toDataURL() ka output.",
    )
    # Client ka capture timestamp (epoch ms). Server ise sirf pass-through
    # karta hai; clock skew ki wajah se ise server-side compare nahi karte,
    # client apne hi clock se age nikaalta hai (skew cancel ho jata hai).
    captured_at: int | None = Field(default=None)


class StopMessage(BaseModel):
    """Live loop rokta hai lekin connection khula rehta hai (pause toggle)."""

    type: Literal["stop"] = "stop"


# =====================================================
# Server → Client
# =====================================================
class SessionReadyMessage(BaseModel):
    """
    Pehla message — auth pass hone ke baad. Client ko batata hai ke konsa
    provider chal raha hai aur latency kaisi expect karni hai, taake UI
    honest expectation set kar sake ("~5s per update") na ke jhoota 30fps.
    """

    type: Literal["session_ready"] = "session_ready"
    session_id: str
    provider: str
    min_interval_ms: int
    max_frame_dimension: int


class RequestFrameMessage(BaseModel):
    """
    "Main free hoon — ABHI ka frame bhejo." Pull-based pacing ka core.
    Client is message par capture karta hai, pehle se buffer nahi karta.
    """

    type: Literal["request_frame"] = "request_frame"


class DetectionsMessage(BaseModel):
    """
    Ek frame ka detection result. `frame_id` wapas bhejte hain taake client
    box ko sahi frame se anchor kar sake aur uski age dikha sake.

    `latency_ms` = server-side detect duration; UI isay HUD mein dikhati hai
    aur user ko samajh aata hai ke update itni slow kyun hai.
    """

    type: Literal["detections"] = "detections"
    frame_id: int
    detections: list[DetectionOut]
    count: int
    provider: str
    image_size: ImageSize
    latency_ms: int
    captured_at: int | None = None


class StreamErrorMessage(BaseModel):
    """
    Recoverable error — connection band nahi hota. Ek frame ka fail hona
    (corrupt image, provider timeout) poori session nahi maarna chahiye;
    client warning dikha ke agle `request_frame` ka intezaar karta hai.
    """

    type: Literal["error"] = "error"
    error: str
    fatal: bool = False
    frame_id: int | None = None
