"""
Sales agent (Phase 5/9): deterministic BANT enrichment, qualification,
0-100 scoring, routing and follow-ups. Same input => same score, always.
"""

from __future__ import annotations

from string import Template

from app.agents.base import AgentResult, BaseAgent
from app.prompts.sales_prompt import (
    AUTHORITY_TITLES,
    FOLLOWUP_TEMPLATES,
    FREE_EMAIL_DOMAINS,
    NEED_KEYWORDS,
    URGENCY_KEYWORDS,
)

HOT, WARM, COLD = 75, 50, 20
ESCALATION_SCORE = 80


def enrich_lead(lead: dict) -> dict:
    email = (lead.get("email") or "").lower()
    domain = email.split("@")[-1] if "@" in email else None
    phone = (lead.get("phone") or "").replace(" ", "")
    enrichment = {
        "email_domain": domain,
        "lead_type": (
            "individual" if (not domain or domain in FREE_EMAIL_DOMAINS) else "business"
        ),
        "company_guess": lead.get("company")
        or (
            domain.split(".")[0].title()
            if domain and domain not in FREE_EMAIL_DOMAINS
            else None
        ),
        "country_guess": (
            "Pakistan"
            if phone.startswith(("+92", "0092", "03"))
            else (
                "UAE"
                if phone.startswith(("+971", "00971"))
                else "India" if phone.startswith("+91") else None
            )
        ),
        "contactable": bool(email or phone),
    }
    return enrichment


def score_lead(lead: dict, avg_price: float = 0.0) -> dict:
    text = f"{lead.get('message') or ''} {lead.get('need') or ''}".lower()
    budget = float(lead.get("budget") or 0)
    ref = max(avg_price, 1.0)

    if budget >= 5 * ref:
        b = 30
    elif budget >= 2 * ref:
        b = 22
    elif budget >= ref:
        b = 15
    elif budget > 0:
        b = 8
    else:
        b = 10 if any(w in text for w in ("price", "quote", "budget", "cost")) else 4

    dm = lead.get("is_decision_maker")
    title_text = f"{text} {(lead.get('company') or '').lower()}"
    if dm is True:
        a = 20
    elif dm is False:
        a = 3
    else:
        a = 14 if any(f" {t}" in f" {title_text}" for t in AUTHORITY_TITLES) else 8

    need_hits = sum(1 for k in NEED_KEYWORDS if k in text)
    n = min(25, 6 + need_hits * 5) if text.strip() else 3
    if lead.get("need") and len(str(lead["need"])) > 10:
        n = min(25, n + 4)

    days = lead.get("timeline_days")
    if days is not None:
        t = 15 if days <= 7 else 11 if days <= 30 else 6 if days <= 90 else 2
    else:
        t = 13 if any(k in text for k in URGENCY_KEYWORDS) else 4

    e = 0
    e += 3 if lead.get("email") else 0
    e += 3 if lead.get("phone") else 0
    e += 2 if lead.get("company") else 0
    e += 2 if lead.get("source") in ("referral", "website", "campaign") else 0

    total = max(0, min(100, b + a + n + t + e))
    if total >= HOT:
        qualification = "hot"
    elif total >= WARM:
        qualification = "warm"
    elif total >= COLD:
        qualification = "cold"
    else:
        qualification = "unqualified"
    return {
        "score": total,
        "qualification": qualification,
        "breakdown": {
            "budget": b,
            "authority": a,
            "need": n,
            "timeline": t,
            "engagement": e,
        },
    }


def route_lead(score: int, qualification: str) -> dict:
    if score > ESCALATION_SCORE:
        return {"route": "human_sales_rep", "status": "escalated", "escalate": True}
    if qualification == "hot":
        return {"route": "sales_agent", "status": "qualified", "escalate": False}
    if qualification == "warm":
        return {"route": "nurture_campaign", "status": "nurturing", "escalate": False}
    return {
        "route": "archive",
        "status": "archived" if qualification == "unqualified" else "nurturing",
        "escalate": False,
    }


class SalesAgent(BaseAgent):
    name = "sales"
    description = (
        "Lead enrichment, BANT qualification, scoring, routing and follow-ups."
    )
    department = "sales"
    allowed_tools = frozenset(
        {
            "list_leads",
            "create_lead",
            "update_crm_lead",
            "create_followup_task",
            "send_email",
            "list_products",
            "get_customer_segments",
        }
    )

    def avg_price(self, context) -> float:
        prices = [float(p.get("price") or 0) for p in context.products]
        return sum(prices) / len(prices) if prices else 0.0

    async def run(self, task, context):
        if task.get("mode") == "qualify_lead":
            return await self.qualify(task["lead"], context)
        return self.sell_support(task, context)

    async def qualify(self, lead: dict, context) -> AgentResult:
        enrichment = enrich_lead(lead)
        scored = score_lead(lead, self.avg_price(context))
        routing = route_lead(scored["score"], scored["qualification"])
        name = (lead.get("full_name") or "there").split()[0]
        followup = Template(
            FOLLOWUP_TEMPLATES.get(scored["qualification"], FOLLOWUP_TEMPLATES["cold"])
        ).safe_substitute(
            name=name,
            business=context.business_name,
            need=lead.get("need") or "your request",
        )
        actions = []
        if lead.get("id"):
            actions.append(
                self.propose(
                    "update_crm_lead",
                    {
                        "lead_id": lead["id"],
                        "status": routing["status"],
                        "qualification": scored["qualification"],
                        "score": scored["score"],
                        "score_breakdown": scored["breakdown"],
                        "enrichment": enrichment,
                        "assigned_to": (
                            "human_sales_rep"
                            if routing["escalate"]
                            else routing["route"]
                        ),
                    },
                    "Persist BANT score + routing",
                )
            )
            if scored["qualification"] in ("hot", "warm"):
                actions.append(
                    self.propose(
                        "create_followup_task",
                        {
                            "lead_id": lead["id"],
                            "title": f"Follow up with {lead.get('full_name')} ({scored['qualification']})",
                            "channel": (
                                "phone" if scored["qualification"] == "hot" else "email"
                            ),
                            "message": followup,
                            "due_in_days": 0 if scored["qualification"] == "hot" else 2,
                        },
                        "Timely follow-up",
                    )
                )
            if (
                scored["qualification"] == "hot"
                and lead.get("email")
                and not routing["escalate"]
            ):
                actions.append(
                    self.propose(
                        "send_email",
                        {
                            "to": lead["email"],
                            "subject": f"Thanks for your interest in {context.business_name}",
                            "body": followup,
                            "related_type": "lead",
                            "related_id": lead["id"],
                        },
                        "Immediate personal response to a hot lead",
                    )
                )
        return AgentResult(
            agent=self.name,
            output={
                "enrichment": enrichment,
                **scored,
                **routing,
                "followup_message": followup,
            },
            actions=actions,
        )

    def sell_support(self, task, context) -> AgentResult:
        marketing = task.get("marketing") or {}
        campaign = marketing.get("campaign") or {}
        title = f"Respond to inquiries from '{campaign.get('name', 'campaign')}' within 1 hour"
        actions = [
            self.propose(
                "create_followup_task",
                {
                    "title": title[:255],
                    "channel": "whatsapp",
                    "message": "Reply to every campaign inquiry and log it as a lead.",
                    "due_in_days": 1,
                },
                "Lead capture readiness for the campaign",
            )
        ]
        return AgentResult(
            agent=self.name,
            output={
                "lead_capture": {
                    "channels": marketing.get("channels", []),
                    "sla_minutes": 60,
                },
                "qualification_model": "BANT",
                "escalation_threshold": ESCALATION_SCORE,
            },
            actions=actions,
        )
