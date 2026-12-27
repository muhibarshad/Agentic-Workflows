"""
Risk levels + classification of single actions and whole plans (Phase 4/7).
"""

from __future__ import annotations

import enum
from collections.abc import Iterable


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return _RANK[self]

    @classmethod
    def max(cls, levels: Iterable["RiskLevel | str"]) -> "RiskLevel":
        best = cls.LOW
        for level in levels:
            level = cls(level)
            if level.rank > best.rank:
                best = level
        return best

    def __ge__(self, other):  # type: ignore[override]
        return self.rank >= RiskLevel(other).rank

    def __gt__(self, other):  # type: ignore[override]
        return self.rank > RiskLevel(other).rank


_RANK = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


def classify_action(action: str, arguments: dict | None = None) -> RiskLevel:
    """Base risk from the approval matrix, escalated by argument signals."""
    from app.policies.approval_matrix import get_rule

    arguments = arguments or {}
    risk = get_rule(action).risk
    recipients = arguments.get("recipients")
    if isinstance(recipients, list) and len(recipients) > 1 and risk < RiskLevel.HIGH:
        risk = RiskLevel.HIGH
    return risk


def classify_plan(steps: list[dict]) -> RiskLevel:
    """A plan is as risky as its riskiest step."""
    return RiskLevel.max(step.get("risk_level", "low") for step in steps)
