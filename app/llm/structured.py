"""
Reasoning engine abstraction for agents (structured outputs, Phase 2/4).

AetherOS agents never call an LLM SDK directly. They call a
``ReasoningEngine``:

  * ``HeuristicEngine`` (default, AGENT_ENGINE=heuristic) — deterministic,
    offline, zero cost. Classification by weighted lexicons, generation by
    prompt templates. Fully testable and reproducible.
  * ``LLMEngine`` (AGENT_ENGINE=llm) — uses ``app.llm.LLMClient`` and
    validates JSON against a Pydantic schema, falling back to the heuristic
    result on any failure, so the platform degrades gracefully.

Every call returns usage metadata so the cost tracker can account for it.
"""

from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from string import Template
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.config import settings
from app.core.logging import get_logger
from app.utils.tokens import count_tokens

logger = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)


@dataclass
class Usage:
    engine: str
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0


@dataclass
class Classification:
    label: str
    confidence: float
    scores: dict[str, float] = field(default_factory=dict)
    usage: Usage | None = None


@dataclass
class Generation:
    text: str
    usage: Usage


def _score_lexicon(text: str, lexicon: dict[str, list[str]]) -> dict[str, float]:
    lowered = f" {text.lower()} "
    scores: dict[str, float] = {}
    for label, keywords in lexicon.items():
        score = 0.0
        for kw in keywords:
            weight = 1.0
            if kw.startswith("!"):  # strong signal
                kw, weight = kw[1:], 2.0
            if re.search(rf"(?<![a-z]){re.escape(kw.lower())}", lowered):
                score += weight
        scores[label] = score
    return scores


class ReasoningEngine(ABC):
    name: str

    @abstractmethod
    async def classify(
        self,
        text: str,
        lexicon: dict[str, list[str]],
        default: str,
        instructions: str = "",
    ) -> Classification: ...

    @abstractmethod
    async def generate(
        self, template: str, variables: dict, instructions: str = ""
    ) -> Generation: ...

    async def structured(
        self, prompt: str, schema: type[T], fallback: T
    ) -> tuple[T, Usage]:
        return fallback, Usage(engine=self.name)


class HeuristicEngine(ReasoningEngine):
    name = "heuristic"

    async def classify(self, text, lexicon, default, instructions=""):
        start = time.perf_counter()
        scores = _score_lexicon(text, lexicon)
        best = max(scores, key=lambda k: scores[k]) if scores else default
        total = sum(scores.values())
        if not scores or scores[best] == 0:
            label, confidence = default, 0.3
        else:
            label = best
            confidence = round(
                min(0.99, 0.5 + 0.5 * scores[best] / max(total, 1e-9)), 3
            )
        usage = Usage(
            self.name, None, count_tokens(text), 1, (time.perf_counter() - start) * 1000
        )
        return Classification(label, confidence, scores, usage)

    async def generate(self, template, variables, instructions=""):
        start = time.perf_counter()
        text = Template(template).safe_substitute(
            {k: "" if v is None else v for k, v in variables.items()}
        )
        text = re.sub(r"[ \t]+\n", "\n", text).strip()
        usage = Usage(
            self.name,
            None,
            count_tokens(template),
            count_tokens(text),
            (time.perf_counter() - start) * 1000,
        )
        return Generation(text, usage)


class LLMEngine(HeuristicEngine):
    """LLM-backed engine with heuristic fallback. Only used when
    AGENT_ENGINE=llm AND a provider key is configured."""

    name = "llm"

    def __init__(self):
        from app.llm.llm_client import LLMClient

        self.client = LLMClient()

    async def generate(self, template, variables, instructions=""):
        draft = await super().generate(template, variables)
        start = time.perf_counter()
        try:
            text = await self.client.generate(
                instructions or "Polish this business text. Keep facts unchanged.",
                draft.text,
            )
        except Exception as exc:  # pragma: no cover - network path
            logger.warning(f"LLM generate failed, using heuristic draft: {exc}")
            return draft
        usage = Usage(
            self.name,
            settings.llm_model,
            count_tokens(draft.text),
            count_tokens(text),
            (time.perf_counter() - start) * 1000,
        )
        return Generation(text, usage)

    async def structured(
        self, prompt, schema, fallback
    ):  # pragma: no cover - network path
        start = time.perf_counter()
        try:
            raw = await self.client.generate(
                f"Return ONLY JSON matching this schema: {json.dumps(schema.model_json_schema())}",
                prompt,
            )
            match = re.search(r"\{.*\}", raw, re.S)
            value = schema.model_validate_json(match.group() if match else raw)
            usage = Usage(
                self.name,
                settings.llm_model,
                count_tokens(prompt),
                count_tokens(raw),
                (time.perf_counter() - start) * 1000,
            )
            return value, usage
        except (ValidationError, Exception) as exc:
            logger.warning(f"Structured LLM output invalid, using fallback: {exc}")
            return fallback, Usage(engine="heuristic")


_engine: ReasoningEngine | None = None


def get_reasoning_engine() -> ReasoningEngine:
    global _engine
    if _engine is None:
        if settings.agent_engine == "llm" and settings.openai_api_key:
            _engine = LLMEngine()
        else:
            _engine = HeuristicEngine()
    return _engine
