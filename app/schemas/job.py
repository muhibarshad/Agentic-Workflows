from __future__ import annotations

from pydantic import BaseModel


class JobResponse(BaseModel):
    job_id: str
    status: str          # queued | in_progress | complete | failed
    task: str | None = None      # crawl | ingest | pipeline
    result: dict | None = None   # complete hone ke baad actual result