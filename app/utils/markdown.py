from __future__ import annotations

import re

_MARKDOWN_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)
_MARKDOWN_BOLD_ITALIC_RE = re.compile(r"(\*\*|__|\*|_)")
_MARKDOWN_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MARKDOWN_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def strip_html_tags(text: str) -> str:
    return _HTML_TAG_RE.sub(" ", text)


def remove_markdown_images(text: str) -> str:
    return _MARKDOWN_IMAGE_RE.sub("", text)


def strip_markdown(text: str) -> str:
    """Remove common markdown syntax while preserving readable text."""
    text = strip_html_tags(text)
    text = remove_markdown_images(text)
    text = _MARKDOWN_LINK_RE.sub(r"\1", text)
    text = _MARKDOWN_INLINE_CODE_RE.sub(r"\1", text)
    text = _MARKDOWN_BOLD_ITALIC_RE.sub("", text)
    text = _MARKDOWN_HEADING_RE.sub(r"\1", text)
    return text


def extract_headings(text: str) -> list[str]:
    return [match.group(1).strip() for match in _MARKDOWN_HEADING_RE.finditer(text)]


def clean_markdown_light(text: str) -> str:
    return strip_markdown(text)
