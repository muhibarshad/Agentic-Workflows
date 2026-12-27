"""
Phase 1 — Workspace + Business Profile schemas.

Workspace aur BusinessProfile dono ke request/response schemas yahan hain.
Auth schemas ki tarah, request mein sirf wahi fields hain jo client bhejta hai,
aur response mein kabhi sensitive data (e.g. settings internals) leak nahi hota.

STATUS: CREATE (new file, Phase 1).
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# =====================================================
# Workspace Schemas
# =====================================================


class WorkspaceCreateRequest(BaseModel):
    """
    Naya workspace banane ke liye request body.
    Slug auto-generate hoga name se agar nahi diya — lekin
    client explicitly bhi bhej sakta hai (unique URL ke liye).
    """

    name: str = Field(..., min_length=2, max_length=255)
    slug: str | None = Field(
        None,
        min_length=2,
        max_length=255,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="URL-safe slug, auto-generated agar nahi diya",
    )

    @field_validator("slug", mode="before")
    @classmethod
    def normalize_slug(cls, value: str | None) -> str | None:
        if value is not None:
            return value.strip().lower()
        return value


class WorkspaceUpdateRequest(BaseModel):
    """
    PATCH request — partial update, sirf jo field bheja jaye wahi change hoga.
    """

    name: str | None = Field(None, min_length=2, max_length=255)
    slug: str | None = Field(
        None,
        min_length=2,
        max_length=255,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )


class WorkspaceResponse(BaseModel):
    """
    Workspace ki public info jo API se return hogi.
    Settings JSONB ko yahan expose nahi kiya — admin-only endpoint
    mein alag schema banega agar zaroorat ho.
    """

    id: UUID
    name: str
    slug: str
    plan: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =====================================================
# Business Profile Schemas
# =====================================================


class BusinessProfileCreateRequest(BaseModel):
    """
    Workspace ke andar business profile create karne ke liye.
    Phase 1 mein yeh basic identity hai — detailed onboarding
    (products, customers, policies) Phase 2 mein aayega.
    """

    business_name: str = Field(..., min_length=2, max_length=255)
    industry: str = Field(default="other", max_length=30)
    business_model: str = Field(default="d2c", max_length=20)
    city: str | None = Field(None, max_length=120)
    country: str | None = Field(None, max_length=120)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    timezone: str = Field(default="UTC", max_length=64)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        """Currency code hamesha uppercase hona chahiye (ISO 4217)."""
        return value.upper()


class BusinessProfileUpdateRequest(BaseModel):
    """
    PATCH request — partial update for business profile.
    """

    business_name: str | None = Field(None, min_length=2, max_length=255)
    industry: str | None = Field(None, max_length=30)
    business_model: str | None = Field(None, max_length=20)
    city: str | None = Field(None, max_length=120)
    country: str | None = Field(None, max_length=120)
    currency: str | None = Field(None, min_length=3, max_length=3)
    timezone: str | None = Field(None, max_length=64)

    @field_validator("currency", mode="before")
    @classmethod
    def uppercase_currency(cls, value: str | None) -> str | None:
        if value is not None:
            return value.upper()
        return value


class BusinessProfileResponse(BaseModel):
    """
    Business profile ki full detail jo API se return hogi.
    """

    id: UUID
    workspace_id: UUID
    business_name: str
    industry: str
    business_model: str
    city: str | None
    country: str | None
    currency: str
    timezone: str
    website: str | None = None
    description: str | None = None
    target_market: dict = {}
    policies: dict = {}
    integrations: dict = {}
    goals: dict = {}
    onboarding_step: int = 0
    onboarding_completed: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
