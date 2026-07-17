from __future__ import annotations

from app.utils.markdown import clean_markdown_light
from app.utils.text import clean_text as _clean_text


def clean_markdown(raw_markdown: str) -> str:
    """Main entry point for crawler markdown cleanup."""
    return _clean_text(clean_markdown_light(raw_markdown))


def clean_text(raw_text: str) -> str:
    """Backward-compatible alias used by tests and older call sites."""
    return clean_markdown(raw_text)
