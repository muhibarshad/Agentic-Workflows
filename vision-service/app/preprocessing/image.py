from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.config import settings
from app.core.exceptions import UnsupportedMediaError, ValidationError
from app.core.logging import get_logger

logger = get_logger(__name__)


# =====================================================
# Loaded image container
# =====================================================
@dataclass
class LoadedImage:
    """
    Ek decode + validate ho chuki image ka normalized representation.

    Har provider (OpenAI ho ya local model) isi shape ko consume karta
    hai — isliye raw bytes / PIL object / data-URL ki repeated conversion
    ki zaroorat nahi rehti. Yeh boundary object hai preprocessing aur
    providers ke beech.
    """

    image: Image.Image  # RGB-normalized PIL image (models ke liye)
    raw_bytes: bytes  # original decoded bytes (data-URL banane ke liye)
    mime_type: str  # e.g. "image/png"
    width: int
    height: int
    size_bytes: int

    def to_data_url(self) -> str:
        """
        OpenAI vision API `data:` URL format expect karti hai jab image
        upload (URL ke bajaye) inline bhejni ho. Base64-encoded bytes ko
        `data:<mime>;base64,<payload>` mein wrap karta hai.
        """
        encoded = base64.b64encode(self.raw_bytes).decode("ascii")
        return f"data:{self.mime_type};base64,{encoded}"


# =====================================================
# Public loaders — router/service inhi ko call karte hain
# =====================================================
def load_from_bytes(raw: bytes, declared_mime: str | None = None) -> LoadedImage:
    """
    Raw image bytes se LoadedImage banata hai — yeh central function hai
    jahan saari validation hoti hai. Multipart upload aur base64 dono
    raaste yahin converge karte hain (single source of truth).

    Steps:
      1. Byte-size safety cap (OOM/DoS se bachao)
      2. Pillow se decode + verify (corrupt/fake image detect)
      3. Actual (sniffed) MIME allowed list mein hai ya nahi
      4. Dimension safety cap
      5. RGB normalize (RGBA/grayscale/palette → RGB), taake har provider
         predictable input le
    """
    # ── 1. Byte-size cap ──────────────────────────────────────────────
    size_bytes = len(raw)
    max_bytes = int(settings.max_image_size_mb * 1024 * 1024)
    if size_bytes == 0:
        raise ValidationError("Empty image payload")
    if size_bytes > max_bytes:
        raise ValidationError(
            f"Image too large: {size_bytes / 1_048_576:.2f} MB "
            f"(max {settings.max_image_size_mb} MB)"
        )

    # ── 2. Decode with Pillow ─────────────────────────────────────────
    # NOTE: Image.open() lazy hai — actual decode load()/convert() pe hota
    # hai. Isliye pehle open, phir explicitly load karke corrupt data pakro.
    try:
        pil_image = Image.open(BytesIO(raw))
        pil_image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedMediaError(
            "Could not decode image — file is corrupt or not a valid image"
        ) from exc

    # ── 3. Sniffed MIME check ─────────────────────────────────────────
    # Client-declared MIME pe bharosa mat karo (spoof ho sakti hai) —
    # Pillow ka detected format use karo.
    sniffed_mime = _pillow_format_to_mime(pil_image.format)
    if sniffed_mime not in settings.allowed_image_types:
        raise UnsupportedMediaError(
            f"Unsupported image type '{sniffed_mime or declared_mime or 'unknown'}'. "
            f"Allowed: {', '.join(settings.allowed_image_types)}"
        )

    # ── 4. Dimension cap ──────────────────────────────────────────────
    width, height = pil_image.size
    max_dim = settings.max_image_dimension
    if width > max_dim or height > max_dim:
        raise ValidationError(
            f"Image dimensions {width}x{height} exceed max {max_dim}px per side"
        )

    # ── 5. RGB normalize ──────────────────────────────────────────────
    # Detectors/VLMs generally 3-channel RGB expect karte hain. Alpha ya
    # palette images ko flatten kar do taake downstream surprises na hon.
    if pil_image.mode != "RGB":
        pil_image = pil_image.convert("RGB")

    logger.debug(
        f"Loaded image: {width}x{height} {sniffed_mime} ({size_bytes} bytes)"
    )

    return LoadedImage(
        image=pil_image,
        raw_bytes=raw,
        mime_type=sniffed_mime,
        width=width,
        height=height,
        size_bytes=size_bytes,
    )


def load_from_base64(data: str, declared_mime: str | None = None) -> LoadedImage:
    """
    Base64-encoded image string ko decode karke LoadedImage deta hai.
    JSON API path (`/describe/json` etc.) isay use karta hai.

    Frontend/clients aksar `data:image/png;base64,....` prefix ke saath
    bhejte hain — agar aisa prefix mila to usay strip kar do aur uska
    MIME hint pick kar lo.
    """
    payload = data.strip()

    if payload.startswith("data:"):
        # Format: data:<mime>;base64,<payload>
        try:
            header, payload = payload.split(",", 1)
            if ";" in header and ":" in header:
                declared_mime = header.split(":", 1)[1].split(";", 1)[0] or declared_mime
        except ValueError as exc:
            raise ValidationError("Malformed data URL") from exc

    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValidationError("Invalid base64 image data") from exc

    return load_from_bytes(raw, declared_mime=declared_mime)


# =====================================================
# Internal helpers
# =====================================================
_PILLOW_FORMAT_TO_MIME: dict[str, str] = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "GIF": "image/gif",
    "BMP": "image/bmp",
    "TIFF": "image/tiff",
}


def _pillow_format_to_mime(fmt: str | None) -> str:
    """
    Pillow ka format string (e.g. "JPEG") ko standard MIME type
    ("image/jpeg") mein convert karta hai. Unknown format ke liye
    "application/octet-stream" — jo allowed list mein nahi hoga,
    isliye reject ho jayega (secure default).
    """
    if not fmt:
        return "application/octet-stream"
    return _PILLOW_FORMAT_TO_MIME.get(fmt.upper(), "application/octet-stream")
