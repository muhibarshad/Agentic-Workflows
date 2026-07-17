from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PageResponse(BaseModel):
    """
    Ek crawled page ki detail — jab user apni website ke
    pages list dekhna chahe.
    """

    id: UUID
    website_id: UUID
    url: str
    title: str | None
    content_hash: str
    last_crawled_at: datetime
    created_at: datetime

    # 'markdown' field yahan jaan-boojh kar exclude hai —
    # full page content list endpoint mein bhejna wasteful hai.
    # Agar kabhi single page ka full content chahiye ho to
    # neeche wala PageDetailResponse use hoga.

    model_config = ConfigDict(from_attributes=True)


class PageDetailResponse(PageResponse):
    """
    PageResponse ko extend karke sirf single-page detail view
    ke liye poora markdown content bhi shamil karta hai.
    """

    markdown: str


class PageListResponse(BaseModel):
    """
    Website ke andar saari pages ki list.
    """

    items: list[PageResponse]
    count: int
