"""
Action -> Risk -> Approval mapping (blueprint Phase 7 table).

ApprovalMode:
  never        — execute directly
  recommended  — execute, but surfaced for review (no blocking)
  configurable — blocks only if the business policy flag says so
  always       — always blocks until a human approves
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from app.policies.risk_classifier import RiskLevel


class ApprovalMode(str, enum.Enum):
    NEVER = "never"
    RECOMMENDED = "recommended"
    CONFIGURABLE = "configurable"
    ALWAYS = "always"


@dataclass(frozen=True)
class MatrixRule:
    action: str
    risk: RiskLevel
    approval: ApprovalMode
    policy_flag: str | None = None  # business policy key for CONFIGURABLE
    description: str = ""


_R = RiskLevel
_A = ApprovalMode

APPROVAL_MATRIX: dict[str, MatrixRule] = {
    r.action: r
    for r in [
        # READ ONLY
        MatrixRule(
            "get_business_profile",
            _R.LOW,
            _A.NEVER,
            description="Product/business lookup",
        ),
        MatrixRule("list_products", _R.LOW, _A.NEVER),
        MatrixRule("get_product", _R.LOW, _A.NEVER),
        MatrixRule("check_inventory", _R.LOW, _A.NEVER),
        MatrixRule("get_pricing_policy", _R.LOW, _A.NEVER),
        MatrixRule(
            "get_customer_segments", _R.LOW, _A.NEVER, description="Audience research"
        ),
        MatrixRule("search_knowledge", _R.LOW, _A.NEVER),
        MatrixRule("list_leads", _R.LOW, _A.NEVER),
        MatrixRule("generate_kpi_report", _R.LOW, _A.NEVER),
        # WRITE (reviewable)
        MatrixRule(
            "create_campaign_draft",
            _R.MEDIUM,
            _A.RECOMMENDED,
            description="Campaign draft",
        ),
        MatrixRule(
            "create_lead", _R.MEDIUM, _A.CONFIGURABLE, "require_approval_for_crm"
        ),
        MatrixRule(
            "update_crm_lead", _R.MEDIUM, _A.CONFIGURABLE, "require_approval_for_crm"
        ),
        MatrixRule("draft_customer_reply", _R.LOW, _A.NEVER),
        MatrixRule("create_followup_task", _R.LOW, _A.NEVER),
        # EXTERNAL SIDE EFFECTS
        MatrixRule(
            "send_email",
            _R.MEDIUM,
            _A.CONFIGURABLE,
            "require_approval_for_single_email",
            description="Email to one lead/customer",
        ),
        MatrixRule("send_bulk_email", _R.HIGH, _A.ALWAYS, description="Bulk email"),
        MatrixRule(
            "publish_campaign", _R.HIGH, _A.ALWAYS, description="Publish ad campaign"
        ),
        MatrixRule(
            "apply_discount", _R.MEDIUM, _A.NEVER, description="Discount within limit"
        ),
        MatrixRule("issue_refund", _R.HIGH, _A.ALWAYS, description="Refund"),
        MatrixRule("charge_payment", _R.CRITICAL, _A.ALWAYS, description="Payment"),
        MatrixRule(
            "delete_records", _R.CRITICAL, _A.ALWAYS, description="Delete records"
        ),
    ]
}

_UNKNOWN = MatrixRule(
    "unknown", _R.HIGH, _A.ALWAYS, description="Unknown action — fail safe"
)


def get_rule(action: str) -> MatrixRule:
    """Unknown actions are treated as HIGH risk + always approval (fail-safe)."""
    return APPROVAL_MATRIX.get(action, _UNKNOWN)


def requires_approval(action: str, policies: dict | None = None) -> bool:
    rule = get_rule(action)
    if rule.approval == ApprovalMode.ALWAYS:
        return True
    if rule.approval == ApprovalMode.CONFIGURABLE:
        return bool((policies or {}).get(rule.policy_flag or "", False))
    return False
