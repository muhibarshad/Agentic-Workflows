from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowRunRequest(BaseModel):
    workflow: str = Field(..., examples=["sell_products"])
    input: dict = Field(default_factory=dict)


class ResumeRequest(BaseModel):
    resume: dict | None = Field(
        None, description="Answers (waiting_input) or approval decision"
    )


class WorkflowRunResponse(BaseModel):
    id: UUID
    workflow_name: str
    workflow_version: str
    status: str
    input: dict
    current_node: str | None
    next_node: str | None
    interrupt: dict | None
    error: str | None
    steps_executed: int
    goal_id: UUID | None
    duration_ms: int | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    report: dict | None = None
    trace: list = []

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_run(cls, run) -> "WorkflowRunResponse":
        obj = cls.model_validate(run)
        obj.report = (run.state or {}).get("report")
        obj.trace = (run.state or {}).get("_trace", [])
        return obj


class WorkflowRunDetail(WorkflowRunResponse):
    state: dict


class CheckpointResponse(BaseModel):
    sequence: int
    node: str
    next_node: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkflowDefinitionResponse(BaseModel):
    name: str
    version: str
    description: str
    input_schema: dict
    graph: dict
