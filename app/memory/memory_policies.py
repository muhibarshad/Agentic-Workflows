"""
Memory write policies — WHAT may be stored, WHERE and for HOW LONG.

    IF fact is sensitive:
        store only with explicit permission (encrypted), else reject
    ELIF fact is temporary (session):
        short-term, 1 day
    ELIF fact is stable AND business-approved:
        long-term organization memory
    ELIF agent-learned experience:
        stored as PENDING_REVIEW until a human approves it
    ELSE:
        do not persist
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import timedelta

from app.models.memory import MemoryCategory
from app.utils.sanitizers import contains_pii, detect_prompt_injection

CATEGORY_TTL: dict[str, timedelta | None] = {
    MemoryCategory.BUSINESS_PROFILE.value: timedelta(days=365),
    MemoryCategory.CUSTOMER_PREFERENCE.value: timedelta(days=90),
    MemoryCategory.CAMPAIGN_HISTORY.value: timedelta(days=30),
    MemoryCategory.AGENT_EXPERIENCE.value: timedelta(days=180),
    MemoryCategory.APPROVAL_HISTORY.value: None,  # permanent
    MemoryCategory.SESSION.value: timedelta(days=1),
}

CATEGORY_IMPORTANCE: dict[str, float] = {
    MemoryCategory.BUSINESS_PROFILE.value: 0.9,
    MemoryCategory.APPROVAL_HISTORY.value: 0.8,
    MemoryCategory.CUSTOMER_PREFERENCE.value: 0.7,
    MemoryCategory.AGENT_EXPERIENCE.value: 0.6,
    MemoryCategory.CAMPAIGN_HISTORY.value: 0.5,
    MemoryCategory.SESSION.value: 0.3,
}


class WriteAction(str, enum.Enum):
    STORE_LONG_TERM = "store_long_term"
    STORE_SHORT_TERM = "store_short_term"
    STORE_ENCRYPTED = "store_encrypted"
    STORE_PENDING_REVIEW = "store_pending_review"
    REJECT = "reject"


@dataclass
class MemoryWriteRequest:
    category: str
    key: str
    content: str
    source_type: str
    created_by: str
    business_approved: bool = False
    allow_sensitive: bool = False
    confidence: float = 1.0


@dataclass
class WriteDecision:
    action: WriteAction
    reason: str
    ttl: timedelta | None
    is_sensitive: bool = False

    @property
    def persists(self) -> bool:
        return self.action != WriteAction.REJECT


def decide(request: MemoryWriteRequest) -> WriteDecision:
    category = request.category
    if category not in CATEGORY_TTL:
        return WriteDecision(
            WriteAction.REJECT, f"Unknown memory category '{category}'", None
        )
    if not request.content or not request.content.strip():
        return WriteDecision(WriteAction.REJECT, "Empty content", None)
    if detect_prompt_injection(request.content).is_injection:
        return WriteDecision(
            WriteAction.REJECT, "Content looks like a prompt-injection payload", None
        )
    if request.confidence < 0.3:
        return WriteDecision(WriteAction.REJECT, "Confidence too low to persist", None)

    ttl = CATEGORY_TTL[category]
    if contains_pii(request.content):
        if not request.allow_sensitive:
            return WriteDecision(
                WriteAction.REJECT,
                "Sensitive data (PII) requires explicit permission",
                None,
                True,
            )
        return WriteDecision(
            WriteAction.STORE_ENCRYPTED,
            "Sensitive data stored encrypted with explicit permission",
            ttl,
            True,
        )
    if category == MemoryCategory.SESSION.value:
        return WriteDecision(
            WriteAction.STORE_SHORT_TERM, "Temporary session fact", ttl
        )
    if (
        category == MemoryCategory.AGENT_EXPERIENCE.value
        and not request.business_approved
    ):
        return WriteDecision(
            WriteAction.STORE_PENDING_REVIEW,
            "Agent-learned pattern must be reviewed before use",
            ttl,
        )
    if (
        category == MemoryCategory.BUSINESS_PROFILE.value
        and not request.business_approved
    ):
        return WriteDecision(
            WriteAction.STORE_PENDING_REVIEW,
            "Business facts need business approval to become long-term",
            ttl,
        )
    if category == MemoryCategory.APPROVAL_HISTORY.value:
        return WriteDecision(
            WriteAction.STORE_LONG_TERM, "Immutable approval history", None
        )
    return WriteDecision(WriteAction.STORE_LONG_TERM, "Stable fact", ttl)
