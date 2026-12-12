"""
Quality agent (Phase 7): pre-execution validation of agent outputs —
policy compliance, unsupported claims, catalog consistency, tone.
"""

from __future__ import annotations

from app.agents.base import AgentResult, BaseAgent
from app.prompts.quality_prompt import COMMITMENT_PHRASES, UNSUPPORTED_CLAIMS


def _texts(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v)]
    return []


def review_campaign(campaign: dict, context) -> list[dict]:
    issues = []
    max_disc = float(context.policies.get("max_discount_percent", 20))
    disc = float(campaign.get("discount_percent") or 0)
    if disc > max_disc:
        issues.append(
            {
                "severity": "high",
                "code": "discount_over_limit",
                "message": f"Discount {disc:g}% exceeds policy limit {max_disc:g}% — needs approval",
            }
        )
    text = " ".join(_texts(campaign.get("content", {}))).lower()
    for claim in context.policies.get("forbidden_claims", []):
        if claim.lower() in text:
            issues.append(
                {
                    "severity": "critical",
                    "code": "forbidden_claim",
                    "message": f"Forbidden claim: '{claim}'",
                }
            )
    for claim in UNSUPPORTED_CLAIMS:
        if claim in text:
            issues.append(
                {
                    "severity": "medium",
                    "code": "unsupported_claim",
                    "message": f"Unsupported claim: '{claim}'",
                }
            )
    by_id = {p["id"]: p for p in context.products}
    for pid in campaign.get("product_ids", []):
        p = by_id.get(str(pid))
        if p is None:
            issues.append(
                {
                    "severity": "high",
                    "code": "unknown_product",
                    "message": f"Product {pid} not in catalog",
                }
            )
        elif int(p.get("stock_quantity") or 0) <= 0:
            issues.append(
                {
                    "severity": "high",
                    "code": "out_of_stock",
                    "message": f"'{p['name']}' is out of stock",
                }
            )
        elif float(p.get("margin_percent") or 0) - disc < 5:
            issues.append(
                {
                    "severity": "medium",
                    "code": "margin_erosion",
                    "message": f"Discount leaves <5% margin on '{p['name']}'",
                }
            )
    if not campaign.get("content"):
        issues.append(
            {
                "severity": "medium",
                "code": "missing_content",
                "message": "Campaign has no content",
            }
        )
    for channel, body in (campaign.get("content") or {}).items():
        letters = [c for c in body if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.6:
            issues.append(
                {
                    "severity": "low",
                    "code": "shouting",
                    "message": f"{channel} copy is mostly uppercase",
                }
            )
    return issues


def review_reply(reply: str, context) -> list[dict]:
    issues = []
    lowered = (reply or "").lower()
    for phrase in COMMITMENT_PHRASES:
        if phrase in lowered:
            issues.append(
                {
                    "severity": "high",
                    "code": "unauthorized_commitment",
                    "message": f"Reply promises '{phrase}' without approval",
                }
            )
    for claim in context.policies.get("forbidden_claims", []):
        if claim.lower() in lowered:
            issues.append(
                {
                    "severity": "critical",
                    "code": "forbidden_claim",
                    "message": f"Forbidden claim: '{claim}'",
                }
            )
    if len(lowered) < 40:
        issues.append(
            {"severity": "low", "code": "too_short", "message": "Reply is very short"}
        )
    return issues


class QualityAgent(BaseAgent):
    name = "quality"
    description = "Validates outputs for policy compliance and unsupported claims before execution."
    department = "governance"
    allowed_tools = frozenset({"get_pricing_policy", "search_knowledge"})

    async def run(self, task, context):
        issues: list[dict] = []
        if task.get("campaign"):
            issues += review_campaign(task["campaign"], context)
        if task.get("reply"):
            issues += review_reply(task["reply"], context)
        blocking = [i for i in issues if i["severity"] in ("critical",)]
        needs_approval = [i for i in issues if i["severity"] == "high"]
        return AgentResult(
            agent=self.name,
            output={
                "passed": not blocking,
                "issues": issues,
                "requires_human_review": bool(needs_approval),
                "score": max(
                    0,
                    100
                    - 30 * len(blocking)
                    - 15 * len(needs_approval)
                    - 5 * sum(i["severity"] == "medium" for i in issues),
                ),
            },
        )
