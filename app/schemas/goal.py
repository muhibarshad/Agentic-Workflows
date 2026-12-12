from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import SanitizedModel


class GoalRequest(SanitizedModel):
    goal: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        examples=["Sell my products in Lahore with 100k budget"],
    )


class ClarificationAnswers(BaseModel):
    answers: dict = Field(
        ..., examples=[{"budget": "50000", "target_customer": "women 25-35"}]
    )


class GoalResponse(BaseModel):
    id: UUID
    natural_language: str
    intent: str
    slots: dict
    clarifying_questions: list
    plan: dict
    risk_level: str
    estimated_cost_usd: float
    status: str
    workflow_run_id: UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GoalPreviewResponse(BaseModel):
    intent: str
    intent_confidence: float
    slots: dict
    plan: dict
    needs_clarification: bool
