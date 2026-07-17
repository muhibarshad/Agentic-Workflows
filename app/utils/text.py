from __future__ import annotations

import re
import unicodedata

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTIPLE_SPACES_RE = re.compile(r"[ \t]{2,}")
_MULTIPLE_BLANK_LINES_RE = re.compile(r"\n{3,}")


def normalize_unicode(text: str) -> str:
    return unicodedata.normalize("NFKC", text)


def strip_control_chars(text: str) -> str:
    return _CONTROL_CHARS_RE.sub("", text)


def collapse_whitespace(text: str) -> str:
    text = _MULTIPLE_SPACES_RE.sub(" ", text)
    text = _MULTIPLE_BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def clean_text(text: str) -> str:
    text = normalize_unicode(text)
    text = strip_control_chars(text)
    text = collapse_whitespace(text)
    return text
