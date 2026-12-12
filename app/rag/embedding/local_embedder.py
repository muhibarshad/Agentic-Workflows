"""
Offline hashing embedder (no external API, no model download).

Feature hashing of word unigrams + bigrams + char trigrams into a fixed
dimension, L2-normalized. Not as semantic as a neural model, but
deterministic, fast, free and good enough for keyword-heavy business
knowledge (policies, FAQs). Swappable behind ``BaseEmbedder``.
"""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

_WORD = re.compile(r"[a-z0-9؀-ۿ]+", re.I)
_STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "is",
    "are",
    "be",
    "it",
    "this",
    "that",
    "with",
    "as",
    "at",
    "by",
    "we",
    "you",
    "our",
    "your",
    "i",
    "my",
    "me",
    "do",
    "does",
    "can",
    "will",
    "from",
    "if",
    "how",
    "what",
    "when",
}


def tokenize(text: str) -> list[str]:
    return [
        w
        for w in (m.group().lower() for m in _WORD.finditer(text or ""))
        if w not in _STOP
    ]


class BaseEmbedder(ABC):
    dim: int

    @abstractmethod
    def embed(self, text: str) -> list[float]: ...

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


class HashingEmbedder(BaseEmbedder):
    def __init__(self, dim: int = 384):
        self.dim = dim

    def _bucket(self, feature: str) -> tuple[int, float]:
        digest = hashlib.md5(feature.encode()).digest()
        index = int.from_bytes(digest[:4], "little") % self.dim
        sign = 1.0 if digest[4] & 1 else -1.0
        return index, sign

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        words = tokenize(text)
        features: list[tuple[str, float]] = [(f"w:{w}", 1.0) for w in words]
        features += [(f"b:{a}_{b}", 0.7) for a, b in zip(words, words[1:])]
        for w in words:
            padded = f"#{w}#"
            features += [(f"c:{padded[i:i + 3]}", 0.25) for i in range(len(padded) - 2)]
        for feature, weight in features:
            index, sign = self._bucket(feature)
            vec[index] += sign * weight
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm else vec


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


_embedder: BaseEmbedder | None = None


def get_local_embedder() -> BaseEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = HashingEmbedder()
    return _embedder
