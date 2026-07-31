from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LoadedDetector:
    """
    NVIDIA LocateAnything-3B ka loaded bundle — model + tokenizer +
    processor + resolved device. inference.py isay consume karta hai.

    Yeh ek generative grounding VLM hai (classic detector nahi), isliye
    teenon (model/tokenizer/processor) chahiye hote hain generate() ke liye.
    """

    model: Any
    tokenizer: Any
    processor: Any
    device: str
    dtype: Any


def _resolve_device(configured: str) -> str:
    """
    settings.local_detector_device ("auto"/"cuda"/"cpu") ko concrete
    torch device string mein resolve karta hai.

    LocateAnything realistically NVIDIA GPU maangti hai; CPU pe load to
    ho jayegi lekin inference impractically slow hoga — isliye CPU pe
    ek warning log karte hain.
    """
    import torch

    if configured != "auto":
        return configured

    if torch.cuda.is_available():
        return "cuda"

    logger.warning(
        "No CUDA GPU detected — LocateAnything-3B will run on CPU, which is "
        "impractically slow. Prefer VISION_DETECT_PROVIDER=openai without a GPU."
    )
    return "cpu"


@lru_cache(maxsize=1)
def get_detector() -> LoadedDetector | None:
    """
    Singleton loader — model process lifetime mein ek hi baar load hota
    hai (main app ke reranker.py `@lru_cache` pattern jaisa). Model 3B
    parameters ka hai, load hone mein kaafi waqt + memory leta hai, isliye
    har request pe reload karna out of question hai.

    Graceful degradation (reranker.py jaisa): agar heavy deps (torch/
    transformers) install nahi hain, ya model load fail ho jaye (GPU
    memory, offline, license gating), to None return karta hai. Provider
    layer isay dekh ke ExternalServiceError raise karti hai — poori service
    crash nahi hoti, aur "openai" detect provider phir bhi kaam karta hai.

    NOTE: `trust_remote_code=True` zaroori hai — LocateAnything apna custom
    modeling code HuggingFace repo se load karti hai (Parallel Box Decoding
    wagera transformers mein built-in nahi hai).
    """
    model_path = settings.local_detector_model

    try:
        import torch
        from transformers import AutoModel, AutoProcessor, AutoTokenizer
    except ImportError:
        logger.warning(
            "torch/transformers not installed — local detector unavailable. "
            "Install the optional deps with: uv sync --extra local"
        )
        return None

    try:
        device = _resolve_device(settings.local_detector_device)
        dtype = torch.bfloat16

        logger.info(f"Loading local detector '{model_path}' on {device} (bf16)...")

        tokenizer = AutoTokenizer.from_pretrained(
            model_path, trust_remote_code=True
        )
        processor = AutoProcessor.from_pretrained(
            model_path, trust_remote_code=True
        )
        model = (
            AutoModel.from_pretrained(
                model_path,
                torch_dtype=dtype,
                trust_remote_code=True,
            )
            .to(device)
            .eval()
        )

        logger.info(f"Local detector '{model_path}' loaded successfully")

        return LoadedDetector(
            model=model,
            tokenizer=tokenizer,
            processor=processor,
            device=device,
            dtype=dtype,
        )
    except Exception:
        # Weights download failure, GPU OOM, license gating, ya custom-code
        # incompatibility — kuch bhi ho, service ko zinda rakho.
        logger.warning(
            f"Failed to load local detector '{model_path}' — falling back "
            "(detect via this provider will error; use openai provider)",
            exc_info=True,
        )
        return None


def is_available() -> bool:
    """
    /health endpoint aur provider factory ke liye — bina exception ke
    bata deta hai ke local detector usable hai ya nahi. Side effect: pehli
    call pe model load ho jata hai (warm) aur cache ho jata hai.
    """
    return get_detector() is not None
