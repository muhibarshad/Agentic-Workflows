from __future__ import annotations

from app.core.logging import get_logger
from app.crawler.crawl4ai_client import Crawl4AIClient
from app.crawler.parser import ParsedPage, parse_crawl_results, parse_single_result

logger = get_logger(__name__)


class WebsiteLoader:
    """
    Crawler + Parser ko orchestrate karta hai. Yeh wo boundary hai
    jahan se crawl_service (aur baad mein ingestion pipeline)
    sirf ParsedPage objects ki list leta hai — crawl4ai kabhi
    seedha service layer mein nahi jhankta.
    """

    async def load(self, base_url: str) -> list[ParsedPage]:
        """
        Poori website crawl + parse karke clean pages return karta hai.
        """
        logger.info(f"Loading website: {base_url}")

        async with Crawl4AIClient() as client:
            raw_results = await client.crawl_website(base_url)

        parsed_pages = parse_crawl_results(raw_results)

        logger.info(f"Loaded {len(parsed_pages)} pages from {base_url}")

        return parsed_pages

    async def load_single_page(self, url: str) -> ParsedPage | None:
        """
        Ek single page crawl + parse — future 'refresh this page only'
        feature ke liye.
        """
        async with Crawl4AIClient() as client:
            raw_result = await client.crawl_single_page(url)

        return parse_single_result(raw_result)
