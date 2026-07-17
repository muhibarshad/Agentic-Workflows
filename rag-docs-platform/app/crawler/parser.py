from __future__ import annotations

import hashlib
from dataclasses import dataclass
import re

from app.core.logging import get_logger

logger = get_logger(__name__)


_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)


@dataclass
class ParsedPage:
    """
    Crawler ke raw output ka clean, internal representation.
    Poora baaki app (loader, service, aage ingestion pipeline)
    sirf isi shape se kaam karega — crawl4ai ke CrawlResult se
    seedha kabhi nahi.
    """

    url: str
    title: str | None
    markdown: str
    content_hash: str


# Backward-compatible alias used by tests and older code paths.
PageResult = ParsedPage


def _extract_markdown(result) -> str:
    """
    result.markdown crawl4ai mein ek MarkdownGenerationResult object
    hota hai (ya kabhi kabhi plain string). Agar content filter
    (jaise PruningContentFilter) configure hua ho to 'fit_markdown'
    milta hai (cleaner, noise-free) — warna 'raw_markdown' use karte hain.
    """
    md = result.markdown

    if md is None:
        return ""

    fit = getattr(md, "fit_markdown", None)
    if fit:
        return fit

    raw = getattr(md, "raw_markdown", None)
    if raw:
        return raw

    # fallback agar markdown seedha string ke roop mein aaya ho
    return str(md)


def _compute_content_hash(content: str) -> str:
    """
    Har page ka content fingerprint. Isay page_repository mein
    use karke pata chalega ke recrawl ke waqt content actually
    change hua ya nahi — agar hash same hai to DB write skip
    ho jayega (ingestion pipeline mein bhi yehi hash re-embedding
    avoid karne ke liye kaam aayega, Phase 9 mein).
    """
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _extract_first_heading(markdown: str) -> str | None:
    match = _HEADING_RE.search(markdown)
    if match is None:
        return None
    return match.group(1).strip() or None


def _get_attr_or_key(source, name: str, default=None):
    if isinstance(source, dict):
        return source.get(name, default)
    return getattr(source, name, default)


def parse_crawl_output(raw_result) -> PageResult | None:
    """
    Backward-compatible single-result parser used by tests and older call sites.
    Accepts either a dict-shaped crawl payload or a crawl4ai result object.
    """
    url = _get_attr_or_key(raw_result, "url")
    markdown = _get_attr_or_key(raw_result, "markdown", "")
    title = _get_attr_or_key(raw_result, "title")

    if not url or not markdown or not str(markdown).strip():
        return None

    if not title:
        title = _extract_first_heading(str(markdown))

    clean_markdown = str(markdown)
    return PageResult(
        url=str(url),
        title=title,
        markdown=clean_markdown,
        content_hash=_compute_content_hash(clean_markdown),
    )


def parse_crawl_results(results) -> list[ParsedPage]:
    """
    crawl4ai se aaye hue raw results (list[CrawlResult]) ko
    clean ParsedPage objects ki list mein convert karta hai.

    Jo pages fail hui ya khaali nikli, unhe silently skip karte
    hain (with a warning log) — poora crawl fail nahi hona chahiye
    sirf isliye ke ek page block ho gayi ya empty thi.
    """
    parsed_pages: list[ParsedPage] = []

    for result in results:
        if not result.success:
            logger.warning(
                f"Skipping failed page: {result.url} "
                f"({getattr(result, 'error_message', 'unknown error')})"
            )
            continue

        markdown = _extract_markdown(result)

        if not markdown.strip():
            logger.warning(f"Skipping empty page: {result.url}")
            continue

        title = None
        if result.metadata:
            title = result.metadata.get("title")
        if not title:
            title = _extract_first_heading(markdown)

        parsed_pages.append(
            ParsedPage(
                url=result.url,
                title=title,
                markdown=markdown,
                content_hash=_compute_content_hash(markdown),
            )
        )

    logger.info(f"Parsed {len(parsed_pages)}/{len(results)} pages successfully")

    return parsed_pages


def parse_single_result(result) -> ParsedPage | None:
    """
    crawl_single_page() ke liye — ek single CrawlResult ko
    parse karta hai, ya None agar fail/empty ho.
    """
    parsed = parse_crawl_results([result])
    return parsed[0] if parsed else None


# Backward-compatible alias used by tests.
parse_crawl_output.__test__ = False
