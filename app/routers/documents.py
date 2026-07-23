from __future__ import annotations

from uuid import UUID

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import APIRouter, Query, status

from app.config import settings
from app.dependencies import CurrentUser, DbSession
from app.repositories.page_repository import PageRepository
from app.schemas.job import JobResponse  # neeche define kiya
from app.schemas.page import PageListResponse, PageResponse
from app.schemas.website import (
    WebsiteCreateRequest,
    WebsiteListResponse,
    WebsiteResponse,
)
from app.services.crawl_service import CrawlService

router = APIRouter(prefix="/api/documents", tags=["Documents"])


# ── Helper ────────────────────────────────────────────────────────────
async def _get_redis():
    return await create_pool(RedisSettings.from_dsn(settings.redis_url))


# ── Website CRUD (unchanged) ──────────────────────────────────────────
@router.post(
    "/websites",
    response_model=WebsiteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new website (DB record only — no crawl yet)",
)
async def create_website(
    data: WebsiteCreateRequest, current_user: CurrentUser, db: DbSession
) -> WebsiteResponse:
    """
    Sirf website record banata hai DB mein.
    Crawl ke liye /crawl ya /pipeline call karo.
    """
    service = CrawlService(db)
    return await service.create_website(current_user.id, data)


@router.get("/websites", response_model=WebsiteListResponse)
async def list_websites(
    current_user: CurrentUser, db: DbSession
) -> WebsiteListResponse:
    service = CrawlService(db)
    return await service.list_user_websites(current_user.id)


@router.get("/websites/{website_id}", response_model=WebsiteResponse)
async def get_website(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> WebsiteResponse:
    service = CrawlService(db)
    return await service.get_website(website_id, current_user.id)


@router.get("/websites/{website_id}/pages", response_model=PageListResponse)
async def list_pages(
    website_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> PageListResponse:
    service = CrawlService(db)
    await service.get_website(website_id, current_user.id)  # ownership check

    page_repo = PageRepository(db)
    pages = await page_repo.list_by_website(website_id, limit=limit, offset=offset)
    count = await page_repo.count_by_website(website_id)
    return PageListResponse(
        items=[PageResponse.model_validate(p) for p in pages],
        count=count,
    )


# ── Background job routes ─────────────────────────────────────────────
@router.post(
    "/websites/{website_id}/crawl",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Crawl website pages only (no embedding/ingestion)",
)
async def crawl_website(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> JobResponse:
    """
    Use case: site ka content update hua, fresh pages chahiye.
    Ingest strategy same hai — sirf pages refresh karo.
    """
    service = CrawlService(db)
    await service.get_website(website_id, current_user.id)  # ownership check

    redis = await _get_redis()
    job = await redis.enqueue_job(
        "crawl_website_task",
        str(website_id),
        str(current_user.id),
    )
    await redis.close()

    return JobResponse(job_id=job.job_id, status="queued", task="crawl")


@router.post(
    "/websites/{website_id}/ingest",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Run RAG ingestion on already-crawled pages",
)
async def ingest_website(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> JobResponse:
    """
    Use case: chunking strategy badli, embedding model badla,
    ya vector store reset kiya — pages already DB mein hain.
    """
    service = CrawlService(db)
    await service.get_website(website_id, current_user.id)  # ownership check

    redis = await _get_redis()
    job = await redis.enqueue_job(
        "ingest_website_task",
        str(website_id),
        str(current_user.id),
    )
    await redis.close()

    return JobResponse(job_id=job.job_id, status="queued", task="ingest")


@router.post(
    "/websites/{website_id}/pipeline",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Full pipeline: crawl + ingest in one background job",
)
async def run_pipeline(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> JobResponse:
    """
    Use case: naya website pehli baar setup karna, ya full reset.
    Crawl karo → chunk → embed → store — ek hi job_id se track karo.
    """
    service = CrawlService(db)
    await service.get_website(website_id, current_user.id)  # ownership check

    redis = await _get_redis()
    job = await redis.enqueue_job(
        "crawl_and_ingest_pipeline_task",
        str(website_id),
        str(current_user.id),
    )
    await redis.close()

    return JobResponse(job_id=job.job_id, status="queued", task="pipeline")


# ── Job status polling ────────────────────────────────────────────────
@router.get(
    "/jobs/{job_id}",
    response_model=JobResponse,
    summary="Check background job status",
)
async def get_job_status(job_id: str) -> JobResponse:
    """
    Client is endpoint ko poll kare taake pata chale job complete
    hua ya nahi — WebSocket nahi chahiye simple use case ke liye.
    """
    from arq.jobs import Job, JobStatus

    redis = await _get_redis()
    job = Job(job_id, redis)
    job_status = await job.status()
    result = None
    task = None

    # Get result info regardless of status
    info = await job.result_info()
    if info:
        # Check if the job failed (info.success will be False or check if info.result is an exception)
        if hasattr(info, 'success') and not info.success:
            result = {"error": str(info.result) if info.result else "Unknown error"}
        elif job_status == JobStatus.complete:
            result = info.result
        
        # Try to get the task name from the function if available
        if hasattr(info, 'function'):
            task = info.function

    await redis.close()

    return JobResponse(
        job_id=job_id,
        status=job_status.value,  # queued/in_progress/complete/not_found/deferred
        result=result,
        task=task,
    )
