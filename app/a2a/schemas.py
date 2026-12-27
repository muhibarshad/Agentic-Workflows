"""
A2A protocol message schemas (JSON-RPC 2.0 binding).

Shapes follow the public A2A spec: AgentCard, Message (parts: text/data),
Task (status + artifacts), TaskState lifecycle.
"""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, HttpUrl


class TaskState(str, enum.Enum):
    SUBMITTED = "submitted"
    WORKING = "working"
    INPUT_REQUIRED = "input-required"
    COMPLETED = "completed"
    CANCELED = "canceled"
    FAILED = "failed"
    REJECTED = "rejected"
    AUTH_REQUIRED = "auth-required"
    UNKNOWN = "unknown"


TERMINAL_STATES = {
    TaskState.COMPLETED,
    TaskState.CANCELED,
    TaskState.FAILED,
    TaskState.REJECTED,
}


class TextPart(BaseModel):
    kind: Literal["text"] = "text"
    text: str


class DataPart(BaseModel):
    kind: Literal["data"] = "data"
    data: dict[str, Any]


Part = TextPart | DataPart


class Message(BaseModel):
    kind: Literal["message"] = "message"
    role: Literal["user", "agent"]
    parts: list[Part] = Field(..., min_length=1)
    messageId: str = Field(default_factory=lambda: uuid4().hex)
    taskId: str | None = None
    contextId: str | None = None
    metadata: dict = Field(default_factory=dict)


class TaskStatus(BaseModel):
    state: TaskState
    message: Message | None = None
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class Artifact(BaseModel):
    artifactId: str = Field(default_factory=lambda: uuid4().hex)
    name: str | None = None
    parts: list[Part]


class Task(BaseModel):
    kind: Literal["task"] = "task"
    id: str = Field(default_factory=lambda: uuid4().hex)
    contextId: str = Field(default_factory=lambda: uuid4().hex)
    status: TaskStatus
    artifacts: list[Artifact] = Field(default_factory=list)
    history: list[Message] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class AgentSkill(BaseModel):
    id: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_\-]+$")
    name: str
    description: str
    tags: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    inputModes: list[str] | None = None
    outputModes: list[str] | None = None


class AgentCapabilities(BaseModel):
    streaming: bool = False
    pushNotifications: bool = False
    stateTransitionHistory: bool = False


class SecurityScheme(BaseModel):
    type: Literal["apiKey", "http", "oauth2", "openIdConnect"]
    name: str | None = None
    scheme: str | None = None
    location: Literal["header", "query", "cookie"] | None = Field(None, alias="in")

    model_config = {"populate_by_name": True}


class AgentCard(BaseModel):
    protocolVersion: str = "0.3.0"
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=5)
    url: HttpUrl
    version: str = "1.0.0"
    preferredTransport: str = "JSONRPC"
    capabilities: AgentCapabilities = Field(default_factory=AgentCapabilities)
    defaultInputModes: list[str] = Field(
        default_factory=lambda: ["application/json", "text/plain"]
    )
    defaultOutputModes: list[str] = Field(default_factory=lambda: ["application/json"])
    skills: list[AgentSkill] = Field(..., min_length=1)
    securitySchemes: dict[str, SecurityScheme] = Field(default_factory=dict)
    security: list[dict[str, list[str]]] = Field(default_factory=list)
    provider: dict | None = None


class JSONRPCRequest(BaseModel):
    jsonrpc: Literal["2.0"] = "2.0"
    id: str | int | None = Field(default_factory=lambda: uuid4().hex)
    method: str
    params: dict = Field(default_factory=dict)
