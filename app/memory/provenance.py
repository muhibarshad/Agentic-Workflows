"""
Provenance tracking — every memory fact records where it came from.
"""

from __future__ import annotations

import enum
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


class SourceType(str, enum.Enum):
    USER_INPUT = "user_input"
    AGENT_OUTPUT = "agent_output"
    TOOL_RESULT = "tool_result"
    DOCUMENT = "document"
    APPROVAL = "approval"
    WORKFLOW = "workflow"
    SYSTEM = "system"


@dataclass
class Provenance:
    source_type: SourceType
    created_by: str
    source_id: str | None = None
    workflow_run_id: str | None = None
    evidence: list[str] = field(default_factory=list)
    recorded_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        data = asdict(self)
        data["source_type"] = self.source_type.value
        return data


def explain(entry) -> dict:
    """Human-readable provenance for one MemoryEntry."""
    return {
        "memory_id": str(entry.id),
        "key": entry.key,
        "source_type": entry.source_type,
        "source_id": entry.source_id,
        "created_by": entry.created_by,
        "workflow_run_id": (
            str(entry.workflow_run_id) if entry.workflow_run_id else None
        ),
        "recorded": entry.provenance,
        "confidence": entry.confidence,
        "category": entry.category,
    }
