"""Shared schema helpers."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, field_validator

from app.utils.sanitizers import sanitize_text

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class SanitizedModel(BaseModel):
    """Strips control / zero-width chars from every str field (Phase 11)."""

    @field_validator("*", mode="before")
    @classmethod
    def _sanitize(cls, value):
        if isinstance(value, str):
            return sanitize_text(value)
        return value
