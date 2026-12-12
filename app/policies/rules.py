"""
Business rule definitions evaluated by the policy engine.

Each rule inspects (action, arguments, policies, agent) and returns a
RuleOutcome: it may DENY, ESCALATE the risk / force approval, or pass.
Business-specific limits come from ``BusinessProfile.policies`` (onboarding
step 4) with safe defaults below.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.policies.risk_classifier import RiskLevel
from app.utils.sanitizers import detect_prompt_injection

DEFAULT_POLICIES: dict = {
    "max_discount_percent": 20,
    "hard_max_discount_percent": 60,
    "campaign_budget_approval_threshold": 50_000,
    "refund_auto_limit": 0,
    "require_approval_for_crm": False,
    "require_approval_for_single_email": False,
    "auto_send_support_replies": True,
    "forbidden_claims": [
        "guaranteed results",
        "100% cure",
        "miracle",
        "risk-free",
        "no side effects",
    ],
    "communication_tone": "friendly",
    "bulk_recipient_threshold": 1,
}


def effective_policies(policies: dict | None) -> dict:
    merged = dict(DEFAULT_POLICIES)
    merged.update({k: v for k, v in (policies or {}).items() if v is not None})
    return merged


@dataclass
class RuleOutcome:
    rule: str
    deny: bool = False
    require_approval: bool = False
    escalate_to: RiskLevel | None = None
    reasons: list[str] = field(default_factory=list)

    @property
    def fired(self) -> bool:
        return self.deny or self.require_approval or self.escalate_to is not None


class Rule(Protocol):
    name: str

    def evaluate(
        self,
        action: str,
        args: dict,
        policies: dict,
        agent: str | None,
        trusted_agent: bool,
    ) -> RuleOutcome: ...


def _num(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class DiscountLimitRule:
    name = "discount_limit"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        out = RuleOutcome(self.name)
        if "discount_percent" not in args:
            return out
        discount = _num(args.get("discount_percent"))
        limit = _num(policies["max_discount_percent"])
        hard = _num(policies["hard_max_discount_percent"])
        if discount > hard:
            out.deny = True
            out.reasons.append(f"Discount {discount}% exceeds hard cap {hard}%")
        elif discount > limit:
            out.require_approval = True
            out.escalate_to = RiskLevel.HIGH
            out.reasons.append(f"Discount {discount}% exceeds policy limit {limit}%")
        return out


class CampaignBudgetRule:
    name = "campaign_budget_threshold"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        out = RuleOutcome(self.name)
        if (
            action not in {"create_campaign_draft", "publish_campaign"}
            or "budget" not in args
        ):
            return out
        budget = _num(args.get("budget"))
        threshold = _num(policies["campaign_budget_approval_threshold"])
        if action == "publish_campaign" and budget > threshold:
            out.escalate_to = RiskLevel.HIGH
            out.require_approval = True
            out.reasons.append(
                f"Budget {budget:,.0f} exceeds approval threshold {threshold:,.0f}"
            )
        return out


class RefundLimitRule:
    name = "refund_limit"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        out = RuleOutcome(self.name)
        if action != "issue_refund":
            return out
        amount = _num(args.get("amount"))
        if amount <= 0:
            out.deny = True
            out.reasons.append("Refund amount must be positive")
        return out


class BulkRecipientRule:
    name = "bulk_recipients"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        out = RuleOutcome(self.name)
        recipients = args.get("recipients")
        if isinstance(recipients, list) and len(recipients) > int(
            policies["bulk_recipient_threshold"]
        ):
            out.require_approval = True
            out.escalate_to = RiskLevel.HIGH
            out.reasons.append(f"Message targets {len(recipients)} recipients (bulk)")
        return out


class ForbiddenClaimsRule:
    name = "forbidden_claims"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        out = RuleOutcome(self.name)
        text = " ".join(str(v) for v in _iter_strings(args)).lower()
        hits = [c for c in policies.get("forbidden_claims", []) if c.lower() in text]
        if hits:
            out.deny = True
            out.reasons.append(f"Content contains forbidden claims: {', '.join(hits)}")
        return out


class ArgumentInjectionRule:
    name = "argument_injection"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        out = RuleOutcome(self.name)
        for text in _iter_strings(args):
            result = detect_prompt_injection(text)
            if result.is_injection:
                out.deny = True
                out.reasons.append(
                    f"Tool arguments contain prompt-injection ({', '.join(result.matched)})"
                )
                break
        return out


class SandboxRule:
    """Untrusted (external / unverified) agents may only perform READ actions."""

    name = "sandbox_untrusted_agent"

    def evaluate(self, action, args, policies, agent, trusted_agent):
        from app.policies.approval_matrix import get_rule

        out = RuleOutcome(self.name)
        if not trusted_agent and get_rule(action).risk > RiskLevel.LOW:
            out.deny = True
            out.reasons.append(
                f"Untrusted agent '{agent}' is sandboxed to read-only actions"
            )
        return out


def _iter_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _iter_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _iter_strings(v)


DEFAULT_RULES: list[Rule] = [
    SandboxRule(),
    ArgumentInjectionRule(),
    ForbiddenClaimsRule(),
    DiscountLimitRule(),
    CampaignBudgetRule(),
    RefundLimitRule(),
    BulkRecipientRule(),
]
