from __future__ import annotations

import re
import unicodedata

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MARKDOWN_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MULTIPLE_BLANK_LINES_RE = re.compile(r"\n{3,}")
_MULTIPLE_SPACES_RE = re.compile(r"[ \t]{2,}")


def strip_html_tags(text: str) -> str:
    """
    crawl4ai already markdown deta hai, lekin kabhi kabhi embedded
    iframes/scripts ke leftover HTML tags reh jaate hain — unhe hatao.
    """
    return _HTML_TAG_RE.sub(" ", text)


def remove_images(text: str) -> str:
    """
    Markdown image syntax ![alt](url) embedding/retrieval ke liye
    koi semantic value nahi deta, sirf tokens waste karta hai.
    """
    return _MARKDOWN_IMAGE_RE.sub("", text)


def normalize_unicode(text: str) -> str:
    """
    Websites se aksar weird unicode characters (smart quotes,
    non-breaking spaces) aate hain — inhe consistent form mein
    normalize karna chunking aur embedding dono ke liye behtar hai.
    """
    return unicodedata.normalize("NFKC", text)


def collapse_whitespace(text: str) -> str:
    """
    Multi-column layouts se crawl karne pe bohot zyada blank
    lines/spaces aa jaate hain — yeh chunk boundaries ko ganda
    kar dete hain agar clean na kiya jaye.
    """
    text = _MULTIPLE_SPACES_RE.sub(" ", text)
    text = _MULTIPLE_BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def clean_markdown(raw_markdown: str) -> str:
    """
    Main entry point — crawler se aaya raw markdown lekar ek
    chunking-ready clean version deta hai.
    """
    text = raw_markdown
    text = strip_html_tags(text)
    text = remove_images(text)
    text = normalize_unicode(text)
    text = collapse_whitespace(text)
    return text
