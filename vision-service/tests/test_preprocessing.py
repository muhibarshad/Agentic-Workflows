from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image

from app.core.exceptions import UnsupportedMediaError, ValidationError
from app.preprocessing.image import load_from_base64, load_from_bytes


def _png(size=(4, 4), color=(0, 128, 255)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color=color).save(buf, format="PNG")
    return buf.getvalue()


def test_load_from_bytes_ok(png_bytes):
    img = load_from_bytes(png_bytes, declared_mime="image/png")
    assert img.width == 4
    assert img.height == 4
    assert img.mime_type == "image/png"
    assert img.image.mode == "RGB"


def test_load_rejects_empty():
    with pytest.raises(ValidationError):
        load_from_bytes(b"")


def test_load_rejects_non_image():
    with pytest.raises(UnsupportedMediaError):
        load_from_bytes(b"this is not an image", declared_mime="text/plain")


def test_load_rejects_oversized_dimension(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "max_image_dimension", 2)
    with pytest.raises(ValidationError):
        load_from_bytes(_png(size=(10, 10)))


def test_data_url_roundtrip(png_bytes):
    img = load_from_bytes(png_bytes)
    url = img.to_data_url()
    assert url.startswith("data:image/png;base64,")


def test_load_from_base64_with_data_url_prefix(png_base64):
    img = load_from_base64(f"data:image/png;base64,{png_base64}")
    assert img.width == 4


def test_load_from_base64_invalid():
    with pytest.raises(ValidationError):
        load_from_base64("not-valid-base64!!!")
