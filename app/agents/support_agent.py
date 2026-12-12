"""
Support agent (Phase 5/9): intent + urgency classification, knowledge
retrieval grounding, policy-safe reply drafting, and risk-based routing:

  low risk    -> auto_send (if business policy allows)
  medium risk -> suggest_to_human (draft awaits review)
  high/crit   -> escalate (refunds, complaints, legal threats ALWAYS escalate)
"""

from __future__ import annotations

import re

from app.agents.base import AgentResult, BaseAgent
from app.policies.risk_classifier import RiskLevel
from app.prompts.support_prompt import (
    ACKNOWLEDGEMENTS,
    INTENT_LEXICON,
    INTENT_RISK,
    NEXT_STEPS,
    REPLY_TEMPLATE,
    URGENT_WORDS,
)
from app.utils.sanitizers import detect_prompt_injection


def classify_urgency(text: str) -> str:
    lowered = text.lower()
    caps_ratio = sum(1 for c in text if c.isupper()) / max(
        sum(1 for c in text if c.isalpha()), 1
    )
    if (
        any(w in lowered for w in URGENT_WORDS)
        or caps_ratio > 0.5
        or text.count("!") >= 3
    ):
        return "high"
    if any(w in lowered for w in ("soon", "waiting", "still", "again", "days")):
        return "medium"
    return "low"


def _best_sentences(snippet: str, question: str, limit: int = 2) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", snippet.strip())
    qwords = set(re.findall(r"[a-z]{4,}", question.lower()))
    ranked = sorted(
        sentences,
        key=lambda s: len(qwords & set(re.findall(r"[a-z]{4,}", s.lower()))),
        reverse=True,
    )
    return " ".join(ranked[:limit]).strip()


class SupportAgent(BaseAgent):
    name = "support"
    description = "Ticket classification, knowledge-grounded replies and escalation."
    department = "support"
    allowed_tools = frozenset(
        {
            "search_knowledge",
            "draft_customer_reply",
            "send_email",
            "get_business_profile",
            "list_products",
        }
    )

    async def classify(self, text: str) -> tuple[str, float]:
        result = await self.engine.classify(text, INTENT_LEXICON, default="other")
        return result.label, result.confidence

    async def run(self, task, context):
        ticket = task["ticket"]
        text = f"{ticket.get('subject', '')}\n{ticket.get('message', '')}"
        injection = detect_prompt_injection(text)
        intent, confidence = await self.classify(text)
        urgency = classify_urgency(text)
        risk = RiskLevel(INTENT_RISK.get(intent, "medium"))
        if injection.is_injection:
            risk = RiskLevel.max([risk, RiskLevel.HIGH])
        if urgency == "high" and risk == RiskLevel.LOW:
            risk = RiskLevel.MEDIUM

        knowledge = task.get("knowledge") or context.knowledge
        refs = [k.get("title") for k in knowledge[:3]]
        if knowledge and intent in (
            "faq",
            "order_status",
            "technical",
            "other",
            "refund",
        ):
            answer = _best_sentences(knowledge[0]["content"], text)
        elif intent in ("refund", "complaint", "escalation"):
            answer = "We've recorded the details you shared."
        else:
            answer = "We don't have that information to hand, so we've passed your question to our team."
        tone = context.policies.get("communication_tone", "friendly")
        name = (ticket.get("customer_name") or "there").split()[0]
        greeting = (
            f"Hi {name},"
            if tone in ("friendly", "playful")
            else f"Dear {ticket.get('customer_name') or 'Customer'},"
        )
        gen = await self.engine.generate(
            REPLY_TEMPLATE,
            {
                "greeting": greeting,
                "business": context.business_name,
                "acknowledgement": ACKNOWLEDGEMENTS.get(
                    intent, ACKNOWLEDGEMENTS["other"]
                ),
                "answer": answer,
                "next_step": NEXT_STEPS.get(intent, NEXT_STEPS["other"]),
                "closing": (
                    "Warm regards," if tone != "professional" else "Kind regards,"
                ),
            },
            instructions="Write an empathetic, policy-compliant support reply.",
        )

        if risk >= RiskLevel.HIGH:
            route = "escalate"
        elif risk == RiskLevel.MEDIUM or not knowledge:
            route = "suggest_to_human"
        else:
            route = (
                "auto_send"
                if context.policies.get("auto_send_support_replies", True)
                else "suggest_to_human"
            )

        actions = []
        if ticket.get("id"):
            actions.append(
                self.propose(
                    "draft_customer_reply",
                    {
                        "ticket_id": ticket["id"],
                        "reply": gen.text,
                        "knowledge_refs": [r for r in refs if r],
                    },
                    "Save grounded draft",
                )
            )
            if route == "auto_send" and ticket.get("customer_email"):
                actions.append(
                    self.propose(
                        "send_email",
                        {
                            "to": ticket["customer_email"],
                            "subject": f"Re: {ticket.get('subject', 'Your message')}"[
                                :255
                            ],
                            "body": gen.text,
                            "related_type": "ticket",
                            "related_id": ticket["id"],
                        },
                        "Low-risk ticket, auto-send allowed by policy",
                    )
                )
        return AgentResult(
            agent=self.name,
            output={
                "intent": intent,
                "intent_confidence": confidence,
                "urgency": urgency,
                "risk_level": risk.value,
                "route": route,
                "draft_reply": gen.text,
                "knowledge_refs": refs,
                "injection_flagged": injection.is_injection,
                "grounded": bool(knowledge),
            },
            actions=actions,
            usage=[gen.usage],
            confidence=confidence,
        )
