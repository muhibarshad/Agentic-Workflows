from __future__ import annotations

import base64

# NOTE: vision-service ka apna Settings `VISION_API_KEY` + `OPENAI_API_KEY`
# required fields hain. Tests ko real .env pe depend nahi karna chahiye,
# isliye import se PEHLE env set kar dete hain (deterministic + offline).
import os
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

os.environ.setdefault("VISION_API_KEY", "test-key")
os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")

from app.dependencies import get_vision_service
from app.main import app
from app.providers.base import Detection
from app.schemas.analyze import AnalyzeResponse
from app.schemas.describe import DescribeResponse
from app.schemas.detect import DetectionOut, DetectResponse, ImageSize
from app.services.vision_service import VisionService

TEST_API_KEY = "test-key"


# =====================================================
# Fake service — providers/model ko bypass karta hai
# =====================================================
class FakeVisionService(VisionService):
    """
    Real VisionService ki jagah — koi OpenAI/GPU call nahi. Tests routing,
    auth, preprocessing, aur response shape verify karte hain; provider
    internals ke apne unit tests alag honge (mock ke saath).
    """

    async def describe(self, image, prompt=None, *, enable_trace: bool = True):
        return DescribeResponse(
            description=f"a fake description (prompt={prompt})",
            provider="fake",
            model="fake-model",
        )

    async def analyze(self, image, question, *, enable_trace: bool = True):
        return AnalyzeResponse(
            answer=f"fake answer to: {question}",
            provider="fake",
            model="fake-model",
        )

    async def detect(
        self,
        image,
        labels,
        threshold=None,
        *,
        enable_trace: bool = True,
        session_id: str | None = None,
    ):
        detections = [
            DetectionOut(label=labels[0], confidence=0.9, box=[1.0, 2.0, 3.0, 4.0])
        ]
        return DetectResponse(
            detections=detections,
            count=len(detections),
            provider="fake",
            image_size=ImageSize(width=image.width, height=image.height),
        )


@pytest.fixture
def client() -> TestClient:
    """
    TestClient with the vision service dependency overridden to the fake.
    Auth (require_api_key) ko override NAHI karte — real X-API-Key check
    test karna chahte hain.
    """
    app.dependency_overrides[get_vision_service] = lambda: FakeVisionService()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}


@pytest.fixture
def png_bytes() -> bytes:
    """Tiny in-memory 4x4 red PNG — no disk, no network."""
    buf = BytesIO()
    Image.new("RGB", (4, 4), color=(255, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def png_base64(png_bytes: bytes) -> str:
    return base64.b64encode(png_bytes).decode("ascii")


@pytest.fixture
def sample_detection() -> Detection:
    return Detection(label="person", confidence=0.87, box=[10.0, 20.0, 30.0, 40.0])
