from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    scopes: list[str] = Field(default_factory=lambda: ["tools:read"])
    expires_in_days: int | None = Field(None, ge=1, le=3650)


class ApiKeyResponse(BaseModel):
    id: UUID
    name: str
    prefix: str
    scopes: list[str]
    revoked: bool
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApiKeyCreated(ApiKeyResponse):
    key: str = Field(..., description="Shown ONCE — store it securely")


class RefreshRequest(BaseModel):
    refresh_token: str


class MemberInvite(BaseModel):
    email: EmailStr
    role: str = Field(default="member", pattern="^(admin|member)$")


class MemberRoleUpdate(BaseModel):
    role: str = Field(..., pattern="^(owner|admin|member)$")


class MemberResponse(BaseModel):
    id: UUID
    full_name: str
    email: str
    role: str | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
