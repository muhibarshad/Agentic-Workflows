from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.preprocessing.image import LoadedImage


# =====================================================
# Shared value objects
# =====================================================
@dataclass
class Detection:
    """
    Ek detected object — provider-agnostic shape.

    OpenAI VLM ho ya local GroundingDINO/OWLv2, dono isi shape mein
    result normalize karte hain, taake service/schema layer ko kabhi
    pata na chale ke andar konsa engine chala.

    box: [x1, y1, x2, y2] absolute pixel coordinates (top-left origin).
    """

    label: str
    confidence: float
    box: list[float] = field(default_factory=list)  # [x1, y1, x2, y2]


# =====================================================
# Vision-Language provider (describe / analyze)
# =====================================================
class VisionLanguageProvider(ABC):
    """
    Abstract interface for image → text capabilities (describe, analyze).
    Baaki app isi contract pe depend karta hai, kisi concrete SDK pe nahi
    — bilkul waise jaise main app ka BaseTracer/BaseErrorTracker.

    Future: video/streaming ke liye ek `describe_frames(frames, ...)`
    method yahan add ho sakti hai bina existing callers ko toray.
    """

    #: Provider ka short identifier (response metadata + /health ke liye)
    name: str = "base"

    @abstractmethod
    async def describe(self, image: LoadedImage, prompt: str | None = None) -> str:
        """
        Image ka fOpenAIree-form natural-language description generate karta hai.
        `prompt` optional steering hai (e.g. "focus on safety hazards").
        Yeh wahi method hai jo aage chal ke RAG image-ingestion use karega.
        """
        ...

    @abstractmethod
    async def analyze(self, image: LoadedImage, question: str) -> str:
        """
        Image ke baare mein ek specific sawaal ka jawab deta hai
        (visual question answering) — e.g. "is picture mein kya ho raha
        ho sakta hai?" ya "kitne log hain?".
        """
        ...


# =====================================================
# Object detector provider (detect / locate-anything)
# =====================================================
class ObjectDetectorProvider(ABC):
    """
    Abstract interface for open-vocabulary object detection.
    Do concrete implementations hain:
      - OpenAIVisionProvider  → VLM se structured boxes
      - LocalDetectorProvider → GroundingDINO/OWLv2 (transformers)

    Future: multi-frame / streaming detection ke liye `detect_stream(...)`
    yahan add ho sakta hai — routers/service ko chhune ki zaroorat nahi.
    """

    name: str = "base"

    @abstractmethod
    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float,
    ) -> list[Detection]:
        """
        Diye gaye `labels` (open-vocabulary — koi bhi text ho sakta hai,
        e.g. ["person", "red car", "fire extinguisher"]) ko image mein
        locate karta hai. `threshold` se neeche confidence wale boxes
        drop ho jate hain. Detections ki list return karta hai.
        """
        ...
