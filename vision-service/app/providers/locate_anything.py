from __future__ import annotations

import asyncio

from app.config import settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.model import get_detector, run_detection
from app.preprocessing.image import LoadedImage
from app.providers.base import Detection, ObjectDetectorProvider

logger = get_logger(__name__)


class LocalDetectorProvider(ObjectDetectorProvider):
    """
    NVIDIA LocateAnything-3B backed open-vocabulary detector.

    Yeh sirf ek thin async adapter hai — asli model loading `model/loader.py`
    mein aur inference `model/inference.py` mein hai. Yahan ka kaam:
      1. Loaded detector lena (singleton)
      2. Blocking GPU inference ko thread pool mein offload karna, taake
         event loop block na ho (main app ke async_rerank_chunks jaisa
         `run_in_executor` pattern)

    Agar model available nahi (torch/transformers missing, GPU nahi, ya
    load fail) to ExternalServiceError raise hoti hai — factory usually
    is provider ko select hi tab karti hai jab available ho, lekin yeh
    ek defensive guard hai.
    """

    name = "local"

    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float,
    ) -> list[Detection]:
        detector = get_detector()
        if detector is None:
            raise ExternalServiceError(
                f"Local detector '{settings.local_detector_model}' is not "
                "available (missing deps / GPU / model). Use the 'openai' "
                "detect provider instead."
            )

        loop = asyncio.get_running_loop()
        # Blocking, GPU/CPU-bound generate() ko default ThreadPoolExecutor
        # mein bhejo — event loop free rehta hai baaki requests ke liye.
        return await loop.run_in_executor(
            None,
            run_detection,
            detector,
            image.image,
            labels,
            threshold,
        )
