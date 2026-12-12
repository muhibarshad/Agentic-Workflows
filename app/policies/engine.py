"""
Policy evaluation engine (Phase 7/11).

Pure + synchronous so it can be used by agents, the tool executor, the
quality agent and the evaluation suite alike. Persisting the decision is the
caller's job (``PolicyService``).

Decision precedence:  DENY  >  REQUIRE_APPROVAL  >  ALLOW
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field

from app.policies.approval_matrix import get_rule, requires_approval
from app.policies.risk_classifier import RiskLevel, classify_action
from app.policies.rules import DEFAULT_RULES, Rule, effective_policies


class Decision(str, enum.Enum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass
class PolicyEvaluation:
    action: str
    decision: Decision
    risk_level: RiskLevel
    reasons: list[str] = field(default_factory=list)
    violated_rules: list[str] = field(default_factory=list)
    review_recommended: bool = False

    @property
    def allowed(self) -> bool:
        return self.decision == Decision.ALLOW

    def to_dict(self) -> dict:
        return {
            "action": self.action,
            "decision": self.decision.value,
            "risk_level": self.risk_level.value,
            "reasons": self.reasons,
            "violated_rules": self.violated_rules,
            "review_recommended": self.review_recommended,
        }


class PolicyEngine:
    def __init__(self, rules: list[Rule] | None = None):
        self.rules = rules if rules is not None else DEFAULT_RULES

    def evaluate(
        self,
        action: str,
        arguments: dict | None,
        policies: dict | None = None,
        agent: str | None = None,
        trusted_agent: bool = True,
    ) -> PolicyEvaluation:
        args = arguments or {}
        pol = effective_policies(policies)
        matrix = get_rule(action)
        risk = classify_action(action, args)
        reasons: list[str] = []
        violated: list[str] = []
        deny = False
        need_approval = requires_approval(action, pol)
        if need_approval:
            reasons.append(
                f"Approval matrix: '{action}' is {matrix.risk.value} risk ({matrix.approval.value})"
            )

        for rule in self.rules:
            outcome = rule.evaluate(action, args, pol, agent, trusted_agent)
            if not outcome.fired:
                continue
            violated.append(outcome.rule)
            reasons.extend(outcome.reasons)
            deny = deny or outcome.deny
            need_approval = need_approval or outcome.require_approval
            if outcome.escalate_to is not None:
                risk = RiskLevel.max([risk, outcome.escalate_to])

        if deny:
            decision = Decision.DENY
        elif need_approval:
            decision = Decision.REQUIRE_APPROVAL
        else:
            decision = Decision.ALLOW
        return PolicyEvaluation(
            action=action,
            decision=decision,
            risk_level=risk,
            reasons=reasons,
            violated_rules=violated,
            review_recommended=matrix.approval.value == "recommended",
        )


policy_engine = PolicyEngine()
