from __future__ import annotations

from uuid import UUID

from app.core.logging import get_logger
from app.database import AsyncSessionLocal

# Force-import SQLAlchemy models to populate the declarative registry
from app.models.user import User
from app.models.website import Website
from app.models.page import Page
from app.models.chunk import Chunk
from app.models.chat import Chat

logger = get_logger(__name__)


# ── Task 1: Crawl only ────────────────────────────────────────────────
async def crawl_website_task(ctx: dict, website_id: str, user_id: str) -> dict:
    """
    Sirf crawl karo — pages DB mein save karo.
    Ingestion baad mein manually ya pipeline task se hogi.
    """
    logger.info(f"[CRAWL] Starting website_id={website_id}")

    async with AsyncSessionLocal() as db:
        from app.services.crawl_service import CrawlService
        service = CrawlService(db)
        result = await service.crawl_website(UUID(website_id), UUID(user_id))

    logger.info(f"[CRAWL] Done — {result['pages_crawled']} pages saved")
    return {"status": "crawl_completed", **result}


# ── Task 2: Ingest only ───────────────────────────────────────────────
async def ingest_website_task(ctx: dict, website_id: str, user_id: str) -> dict:
    """
    Sirf ingest karo — pages already DB mein honi chahiye.
    Chunk → embed → pgvector store.
    """
    logger.info(f"[INGEST] Starting website_id={website_id}")

    async with AsyncSessionLocal() as db:
        from app.services.ingestion_service import IngestionService
        service = IngestionService(db)
        result = await service.ingest_website(UUID(website_id), UUID(user_id))

    logger.info(f"[INGEST] Done — {result['chunks_stored']} chunks stored")
    return {"status": "ingest_completed", **result}


# ── Task 3: Pipeline (crawl + ingest chained) ─────────────────────────
async def crawl_and_ingest_pipeline_task(
    ctx: dict, website_id: str, user_id: str
) -> dict:
    """
    Convenience pipeline — crawl karo, phir seedha ingest karo.
    Ek hi job_id se dono track hote hain.

    ARQ mein chaining ka pattern: ek task ke andar doosra task
    enqueue karne ki jagah seedha call karo (same process mein hai)
    — overhead kam, result ek hi response mein.
    """
    logger.info(f"[PIPELINE] Starting website_id={website_id}")

    # Step 1 — crawl (ctx pass karo, same worker context)
    crawl_result = await crawl_website_task(ctx, website_id, user_id)

    if crawl_result.get("pages_crawled", 0) == 0:
        logger.warning(f"[PIPELINE] No pages crawled — skipping ingest")
        return {
            "status": "pipeline_completed",
            "pages_crawled": 0,
            "chunks_stored": 0,
            "warning": "No pages were crawled"
        }

    # Step 2 — ingest (crawl ke fauran baad)
    ingest_result = await ingest_website_task(ctx, website_id, user_id)

    logger.info(f"[PIPELINE] Done")
    return {
        "status": "pipeline_completed",
        "pages_crawled": crawl_result.get("pages_crawled", 0),
        "chunks_stored": ingest_result.get("chunks_stored", 0),
    }


# ── ARQ Worker Settings ───────────────────────────────────────────────
class WorkerSettings:
    from arq.connections import RedisSettings
    from app.config import settings as _s

    functions = [
        crawl_website_task,
        ingest_website_task,
        crawl_and_ingest_pipeline_task,
    ]
    redis_settings = RedisSettings.from_dsn(_s.redis_url)
    max_jobs = 5
    job_timeout = 600
    keep_result = 3600
    max_tries = 3