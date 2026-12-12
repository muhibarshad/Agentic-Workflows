from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ApprovalDecision(BaseModel):
    note: str | None = Field(None, max_length=2000)


class ApprovalResponse(BaseModel):
    id: UUID
    workflow_run_id: UUID | None
    action: str
    arguments: dict
    arguments_hash: str
    risk_level: str
    reason: str | None
    requested_by: str
    status: str
    decided_by: UUID | None
    decision_note: str | None
    decided_at: datetime | None
    expires_at: datetime
    consumed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApprovalDecisionResponse(BaseModel):
    approval: ApprovalResponse
    workflow_run_id: UUID | None = None
    workflow_status: str | None = None
