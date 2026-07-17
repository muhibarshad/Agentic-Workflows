from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def count_tokens(text: str) -> int:
    if not text:
        return 0
    return len(_TOKEN_RE.findall(text))


def fits_in_context(text: str, max_tokens: int) -> bool:
    return count_tokens(text) <= max_tokens


def truncate_to_token_limit(text: str, max_tokens: int) -> str:
    if max_tokens <= 0 or not text:
        return ""

    tokens = _TOKEN_RE.findall(text)
    if len(tokens) <= max_tokens:
        return text

    truncated_tokens = tokens[:max_tokens]
    return " ".join(truncated_tokens).replace(" ", " ").strip()


# Backward-compatible aliases used by newer code paths.
estimate_tokens = count_tokens
truncate_by_token_estimate = truncate_to_token_limit
