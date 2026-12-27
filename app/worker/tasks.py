from __future__ import annotations

from uuid import UUID

from app.core.logging import get_logger
from app.database import AsyncSessionLocal

# Force-import SQLAlchemy models to populate the declarative registry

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
        logger.warning("[PIPELINE] No pages crawled — skipping ingest")
        return {
            "status": "pipeline_completed",
            "pages_crawled": 0,
            "chunks_stored": 0,
            "warning": "No pages were crawled",
        }

    # Step 2 — ingest (crawl ke fauran baad)
    ingest_result = await ingest_website_task(ctx, website_id, user_id)

    logger.info("[PIPELINE] Done")
    return {
        "status": "pipeline_completed",
        "pages_crawled": crawl_result.get("pages_crawled", 0),
        "chunks_stored": ingest_result.get("chunks_stored", 0),
    }


# ── AetherOS: durable workflow execution ─────────────────────────────
async def execute_workflow_run(ctx: dict, run_id: str, workspace_id: str) -> dict:
    """Run (or continue) a workflow out of the request path. Checkpoints after
    every node make this safe to retry: a crashed worker resumes from the
    last completed node instead of starting over."""
    from app.services.workflow_service import WorkflowService

    async with AsyncSessionLocal() as db:
        run = await WorkflowService(db, UUID(workspace_id)).execute(UUID(run_id))
        logger.info(f"workflow run {run_id} -> {run.status}")
        return {"run_id": run_id, "status": run.status}


async def _for_each_workspace(fn) -> dict:
    from sqlalchemy import select

    from app.models import Workspace

    results = {}
    async with AsyncSessionLocal() as db:
        ids = [w for w in (await db.execute(select(Workspace.id))).scalars().all()]
    for ws_id in ids:
        async with AsyncSessionLocal() as db:
            try:
                results[str(ws_id)] = await fn(db, ws_id)
            except Exception as exc:  # one tenant must not break the sweep
                logger.error(f"maintenance failed for {ws_id}: {type(exc).__name__}")
    return results


async def expire_approvals_task(ctx: dict) -> dict:
    from app.services.approval_service import ApprovalService

    async def run(db, ws):
        return await ApprovalService(db, ws).expire_stale()

    return await _for_each_workspace(run)


async def expire_memory_task(ctx: dict) -> dict:
    from app.memory.memory_manager import MemoryManager

    async def run(db, ws):
        return await MemoryManager(db, ws).expire()

    return await _for_each_workspace(run)


async def weekly_report_task(ctx: dict) -> dict:
    """Snapshot KPIs + anomaly detection for every workspace."""
    from app.services.analytics_service import AnalyticsService

    async def run(db, ws):
        report = await AnalyticsService(db, ws).report(persist=True)
        return {"anomalies": len(report.get("anomalies", []))}

    return await _for_each_workspace(run)


# ── ARQ Worker Settings ───────────────────────────────────────────────
class WorkerSettings:
    from arq import cron
    from arq.connections import RedisSettings
    from app.config import settings as _s

    functions = [
        crawl_website_task,
        ingest_website_task,
        crawl_and_ingest_pipeline_task,
        execute_workflow_run,
        expire_approvals_task,
        expire_memory_task,
        weekly_report_task,
    ]
    cron_jobs = [
        cron(expire_approvals_task, minute={0, 15, 30, 45}),
        cron(expire_memory_task, hour={3}, minute={0}),
        cron(weekly_report_task, weekday={0}, hour={6}, minute={0}),  # Monday 06:00 UTC
    ]
    redis_settings = RedisSettings.from_dsn(_s.redis_url)
    max_jobs = 5
    job_timeout = 600
    keep_result = 3600
    max_tries = 3
