from __future__ import annotations

import re

from PIL import Image

from app.config import settings
from app.core.logging import get_logger
from app.model.loader import LoadedDetector
from app.providers.base import Detection

logger = get_logger(__name__)


# LocateAnything ka output text hota hai jismein structured coordinate tokens
# embed hote hain: <box><x1><y1><x2><y2></box>. Coordinates normalized integers
# [0, 1000] range mein hoti hain (pixels nahi) — inhe image size se scale karna
# parta hai. (Model card se verbatim regex.)
_BOX_PATTERN = re.compile(r"<box><(\d+)><(\d+)><(\d+)><(\d+)></box>")

# Detection prompt template — categories `</c>` se join hoti hain (model card).
_DETECT_PROMPT = "Locate all the instances that matches the following description: {cats}."


def run_detection(
    detector: LoadedDetector,
    image: Image.Image,
    labels: list[str],
    threshold: float,
) -> list[Detection]:
    """
    BLOCKING inference — LocateAnything-3B se open-vocabulary detection.
    Provider layer isay `loop.run_in_executor` ke through call karti hai,
    kyunki yeh GPU/CPU-bound generate() hai jo event loop ko block kar degi
    (main app ke reranker `_rerank_sync` jaisa pattern).

    Flow:
      1. Categories ko `</c>` se join karke detection prompt banao
      2. Chat template apply karke multimodal inputs banao
      3. model.generate(...) se text output lo
      4. `<box>...` tokens parse karke pixel-space Detection list banao

    NOTE (threshold): LocateAnything confidence scores emit NAHI karti —
    output sirf boxes + inline labels deta hai. Isliye har detection ko
    confidence=1.0 milti hai, aur `threshold` yahan effectively no-op hai
    (parameter interface consistency ke liye rakha hai — OpenAI provider
    isay honor karta hai). Yeh behaviour /health aur response metadata mein
    transparent hai.
    """
    if not labels:
        return []

    cats = "</c>".join(label.strip() for label in labels if label.strip())
    prompt = _DETECT_PROMPT.format(cats=cats)

    answer = _generate(detector, image, prompt)

    detections = _parse_boxes(answer, labels, image.width, image.height)

    logger.info(
        f"Local detector produced {len(detections)} detections "
        f"for {len(labels)} label(s)"
    )
    # threshold ko touch nahi karte (upar wali note dekho) — lekin agar future
    # model version scores de, to yahan filter add ho sakta hai.
    return detections


def _generate(detector: LoadedDetector, image: Image.Image, prompt: str) -> str:
    """
    Model card ka `predict()` core — messages banao, chat template apply
    karo, vision info process karo, aur generate() call karo. Sirf final
    answer text return karta hai.
    """
    import torch

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": prompt},
            ],
        }
    ]

    processor = detector.processor
    tokenizer = detector.tokenizer

    text = processor.py_apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    images, videos = processor.process_vision_info(messages)
    inputs = processor(
        text=[text], images=images, videos=videos, return_tensors="pt"
    ).to(detector.device)

    pixel_values = inputs["pixel_values"].to(detector.dtype)

    with torch.no_grad():
        response = detector.model.generate(
            pixel_values=pixel_values,
            input_ids=inputs["input_ids"],
            attention_mask=inputs["attention_mask"],
            image_grid_hws=inputs.get("image_grid_hws", None),
            tokenizer=tokenizer,
            max_new_tokens=settings.local_detector_max_new_tokens,
            use_cache=True,
            generation_mode=settings.local_detector_generation_mode,
            do_sample=False,  # detection deterministic chahiye — no sampling
            repetition_penalty=1.1,
            verbose=False,
        )

    # generate() ya to string deta hai ya (answer, history, stats) tuple
    answer = response[0] if isinstance(response, tuple) else response
    return answer if isinstance(answer, str) else str(answer)


def _parse_boxes(
    answer: str,
    labels: list[str],
    image_width: int,
    image_height: int,
) -> list[Detection]:
    """
    Model output text se `<box><x1><y1><x2><y2></box>` tokens nikaal ke
    pixel-space Detection banata hai (model card ka `parse_boxes` adapt
    kiya hua).

    Label attribution: LocateAnything labels ko inline text mein rakhta hai,
    strict per-box mapping guarantee nahi. Simple + robust heuristic — agar
    sirf ek category maangi thi to har box usi label ko assign karo; warna
    ek generic joined-label use karo. (Future: output ke text spans parse
    karke exact label mapping — abhi over-engineer nahi kar rahe.)
    """
    single_label = labels[0].strip() if len(labels) == 1 else None
    fallback_label = single_label or ", ".join(l.strip() for l in labels)

    detections: list[Detection] = []
    for match in _BOX_PATTERN.finditer(answer):
        x1, y1, x2, y2 = (int(g) for g in match.groups())
        detections.append(
            Detection(
                label=fallback_label,
                confidence=1.0,  # LocateAnything scores nahi deti
                box=[
                    x1 / 1000 * image_width,
                    y1 / 1000 * image_height,
                    x2 / 1000 * image_width,
                    y2 / 1000 * image_height,
                ],
            )
        )
    return detections
