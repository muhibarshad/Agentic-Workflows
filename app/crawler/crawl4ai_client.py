from __future__ import annotations

from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class Crawl4AIClient:
    """
    crawl4ai ke AsyncWebCrawler ka thin wrapper.

    Usage:
        async with Crawl4AIClient() as client:
            results = await client.crawl_website("https://docs.example.com")
    """

    def __init__(self) -> None:
        self._browser_config = BrowserConfig(
            headless=True,
            verbose=False,  # Keeping this false to suppress playwright stack trace spam
        )
        self._crawler: AsyncWebCrawler | None = None

    async def __aenter__(self) -> "Crawl4AIClient":
        self._crawler = AsyncWebCrawler(config=self._browser_config)
        await self._crawler.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._crawler is not None:
            await self._crawler.__aexit__(exc_type, exc, tb)

    def _ensure_started(self) -> AsyncWebCrawler:
        if self._crawler is None:
            raise RuntimeError(
                "Crawl4AIClient must be used inside an 'async with' block"
            )
        return self._crawler

    async def crawl_website(self, base_url: str):
        """
        Pura website deep-crawl karta hai — base_url se start karke,
        internal links follow karte hue, settings.max_crawl_depth
        levels tak.

        Returns: list[CrawlResult] (ek result har crawled page ke liye)
        """
        crawler = self._ensure_started()

        deep_crawl_strategy = BFSDeepCrawlStrategy(
            max_depth=settings.max_crawl_depth,
            include_external=False,  # sirf isi domain ke andar raho
            max_pages=settings.max_pages_safety_cap,
        )

        run_config = CrawlerRunConfig(
            deep_crawl_strategy=deep_crawl_strategy,
            cache_mode=CacheMode.BYPASS,  # hamesha fresh content lo
            semaphore_count=settings.max_concurrent_requests,
            stream=False,  # sab results ek saath chahiye, ek ek karke nahi
            verbose=settings.debug,
        )

        logger.info(
            f"Deep crawl starting: {base_url} "
            f"(depth={settings.max_crawl_depth}, "
            f"max_pages={settings.max_pages_safety_cap}, "
            f"concurrency={settings.max_concurrent_requests})"
        )

        results = await crawler.arun(url=base_url, config=run_config)
        return results

    async def crawl_single_page(self, url: str):
        """
        Sirf ek page crawl karna — future mein 're-crawl single page'
        jaisi feature ke liye chahiye hoga (deep crawl ke bagair).

        Returns: single CrawlResult
        """
        crawler = self._ensure_started()

        run_config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)

        result = await crawler.arun(url=url, config=run_config)
        return result
