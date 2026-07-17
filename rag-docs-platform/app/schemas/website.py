from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict, HttpUrl, field_validator

# =====================================================
# Request Schemas
# =====================================================


class WebsiteCreateRequest(BaseModel):
    """
    Naya website register + crawl trigger karne ke liye request body.
    """

    name: str = Field(..., min_length=2, max_length=255)
    base_url: HttpUrl = Field(
        ...,
        description="Root URL jahan se crawling shuru hogi",
    )

    @field_validator("base_url")
    @classmethod
    def normalize_url(cls, value: HttpUrl) -> HttpUrl:
        return str(value).rstrip("/")


class WebsiteUpdateRequest(BaseModel):
    """
    PATCH request — dono fields optional hain, jo bheja jaye
    sirf wahi update ho (partial update pattern).
    """

    name: str | None = Field(None, min_length=2, max_length=255)
    base_url: HttpUrl | None = None


# =====================================================
# Response Schemas
# =====================================================


class WebsiteResponse(BaseModel):
    """
    Single website ki full detail.
    """

    id: UUID
    user_id: UUID
    name: str
    base_url: str
    total_pages: int
    created_at: datetime
    ingestion_status: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WebsiteListResponse(BaseModel):
    """
    List endpoint ke liye — pagination-ready structure.
    Abhi simple rakha hai, baad mein 'total', 'page', 'size'
    fields easily add ho sakti hain.
    """

    items: list[WebsiteResponse]
    count: int
