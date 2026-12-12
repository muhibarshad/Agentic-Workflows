"""
Goal Planner agent (Phase 4): natural-language goal -> intent + slots ->
clarifying questions -> structured, risk-aware, cost-estimated plan.

Pure function of (goal text, AgentContext) — no DB access — so it is
trivially testable and evaluated by the golden dataset in
``evaluations/goal_planning``.
"""

from __future__ import annotations

import re

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.observability.cost_tracker import estimate_cost
from app.policies.approval_matrix import get_rule, requires_approval
from app.policies.engine import policy_engine
from app.policies.risk_classifier import RiskLevel, classify_plan
from app.prompts.planner_prompt import (
    AUDIENCE_DESCRIPTORS,
    CHANNELS,
    INTENT_KPIS,
    INTENT_LEXICON,
    INTENT_TO_WORKFLOW,
    KNOWN_CITIES,
    QUESTIONS,
)
from app.utils.sanitizers import detect_prompt_injection

_MULTIPLIERS = {
    "k": 1_000,
    "thousand": 1_000,
    "lac": 100_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "lacs": 100_000,
    "m": 1_000_000,
    "million": 1_000_000,
    "mn": 1_000_000,
    "crore": 10_000_000,
}
_CURRENCY_WORDS = {
    "rs": "PKR",
    "rs.": "PKR",
    "pkr": "PKR",
    "rupees": "PKR",
    "$": "USD",
    "usd": "USD",
    "dollars": "USD",
    "aed": "AED",
    "dirham": "AED",
    "inr": "INR",
    "sar": "SAR",
    "bdt": "BDT",
    "taka": "BDT",
}
_NUM = r"(\d[\d,]*(?:\.\d+)?)"
_MULT = r"(k|thousand|lacs?|lakhs?|m|million|mn|crore)?"
_CUR = r"(rs\.?|pkr|rupees|\$|usd|dollars|aed|dirham|inr|sar|bdt|taka)"
_BUDGET_PATTERNS = [
    re.compile(
        rf"(?:budget|spend|spending|invest)\D{{0,15}}?{_CUR}?\s*{_NUM}\s*{_MULT}\b\s*{_CUR}?",
        re.I,
    ),
    re.compile(rf"{_CUR}\s*{_NUM}\s*{_MULT}\b", re.I),
    re.compile(rf"{_NUM}\s*{_MULT}\s*{_CUR}\b", re.I),
    re.compile(rf"{_NUM}\s*(k|lacs?|lakhs?|million|crore)\b", re.I),
]
_DURATION = re.compile(r"(\d+)\s*(day|week|month)s?", re.I)
_DISCOUNT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%", re.I)
_TARGET_COUNT = re.compile(
    r"(\d[\d,]*)\s*(?:new\s+|more\s+|qualified\s+|extra\s+)?(leads|customers|orders|sales)",
    re.I,
)
_GENERIC_PRODUCT = re.compile(r"\b(my|our)\s+(product|item)\b", re.I)
_GENERIC_PRODUCTS = re.compile(
    r"\b(my|our|all)\s+(products|items|catalog|range)\b", re.I
)


def _to_number(raw: str, mult: str | None) -> float:
    value = float(raw.replace(",", ""))
    if mult:
        value *= _MULTIPLIERS.get(mult.lower(), 1)
    return value


def extract_budget(text: str, default_currency: str) -> tuple[float, str] | None:
    for pattern in _BUDGET_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        groups = [g for g in m.groups()]
        cur = None
        num = None
        mult = None
        for g in groups:
            if g is None:
                continue
            gl = g.lower()
            if gl in _CURRENCY_WORDS and cur is None:
                cur = _CURRENCY_WORDS[gl]
            elif re.fullmatch(r"\d[\d,]*(?:\.\d+)?", g) and num is None:
                num = g
            elif gl in _MULTIPLIERS and mult is None:
                mult = gl
        if num is None:
            continue
        value = _to_number(num, mult)
        if value <= 0:
            continue
        return value, cur or default_currency
    return None


def extract_slots(text: str, context: AgentContext) -> dict:
    lowered = text.lower()
    slots: dict = {}

    budget = extract_budget(text, context.currency)
    if budget:
        slots["budget"], slots["currency"] = budget[0], budget[1]

    cities = [c for c in KNOWN_CITIES if re.search(rf"\b{re.escape(c)}\b", lowered)]
    if cities:
        slots["location"] = cities[0].title()

    channels = [
        c
        for c in CHANNELS
        if c in lowered or (c == "instagram" and re.search(r"\binsta\b", lowered))
    ]
    if channels:
        slots["channels"] = channels

    m = _DURATION.search(text)
    if m:
        n, unit = int(m.group(1)), m.group(2).lower()
        slots["duration_days"] = n * {"day": 1, "week": 7, "month": 30}[unit]

    m = _DISCOUNT.search(text)
    if m:
        slots["discount_percent"] = float(m.group(1))

    m = _TARGET_COUNT.search(text)
    if m:
        slots["target_count"] = int(m.group(1).replace(",", ""))
        slots["target_metric"] = m.group(2).lower()

    # products — explicit catalog mentions win over generic phrases
    matched = []
    for p in context.products:
        name = (p.get("name") or "").lower()
        tokens = [t for t in re.findall(r"[a-z0-9]+", name) if len(t) > 3]
        if name and (
            name in lowered
            or (
                tokens
                and sum(t in lowered for t in tokens)
                >= max(1, len(tokens) // 2 + (len(tokens) > 2))
            )
        ):
            matched.append(p)
        elif p.get("category") and p["category"].lower() in lowered:
            matched.append(p)
    if matched:
        slots["product_ids"] = [p["id"] for p in matched]
        slots["product_names"] = [p["name"] for p in matched]
    elif _GENERIC_PRODUCTS.search(text):
        slots["products_scope"] = "all"
    elif _GENERIC_PRODUCT.search(text):
        slots["products_scope"] = "unspecified_single"

    # target customer — segment names or audience descriptors
    seg_hits = [
        s for s in context.segments if s.get("name") and s["name"].lower() in lowered
    ]
    if seg_hits:
        slots["target_segment"] = seg_hits[0]["name"]
    else:
        desc = [
            d for d in AUDIENCE_DESCRIPTORS if re.search(rf"\b{re.escape(d)}", lowered)
        ]
        if desc:
            slots["target_customer"] = " ".join(desc)
        age = re.search(r"\b(\d{2})\s*(?:-|to)\s*(\d{2})\b", lowered)
        if age and "target_customer" not in slots:
            slots["target_customer"] = f"age {age.group(1)}-{age.group(2)}"
    return slots


class PlannerAgent(BaseAgent):
    name = "planner"
    description = (
        "Turns natural-language goals into structured, risk-aware execution plans."
    )
    department = "core"
    allowed_tools = frozenset(
        {
            "get_business_profile",
            "list_products",
            "get_customer_segments",
            "get_pricing_policy",
        }
    )

    async def classify_intent(self, text: str) -> tuple[str, float]:
        result = await self.engine.classify(text, INTENT_LEXICON, default="unknown")
        return result.label, result.confidence

    def missing_slots(
        self, intent: str, slots: dict, context: AgentContext
    ) -> tuple[list[str], list[str]]:
        """Returns (blocking, optional) missing slot names."""
        blocking: list[str] = []
        optional: list[str] = []
        if intent == "unknown":
            return ["intent"], []
        if intent == "sell_products":
            if "budget" not in slots:
                blocking.append("budget")
            scope = slots.get("products_scope")
            if "product_ids" not in slots:
                if (
                    not context.products
                    or scope == "unspecified_single"
                    and len(context.products) != 1
                ):
                    blocking.append("product")
                elif scope is None and len(context.products) > 1:
                    optional.append("product")
            if not slots.get("target_segment") and not slots.get("target_customer"):
                if not context.segments or not slots.get("location"):
                    blocking.append("target_customer")
                else:
                    optional.append("target_customer")
            if "channels" not in slots:
                optional.append("channels")
            if "duration_days" not in slots:
                optional.append("duration")
        elif intent == "lead_generation":
            if "channels" not in slots:
                optional.append("channels")
        return blocking, optional

    def _steps(self, intent: str, slots: dict, context: AgentContext) -> list[dict]:
        S = []

        def step(name, agent, tool, description, depends_on=None, args=None):
            rule = get_rule(tool) if tool else None
            risk = rule.risk if rule else RiskLevel.LOW
            needs = requires_approval(tool, context.policies) if tool else False
            if tool and args:
                ev = policy_engine.evaluate(tool, args, context.policies, agent=agent)
                risk = RiskLevel.max([risk, ev.risk_level])
                needs = needs or ev.decision.value == "require_approval"
            S.append(
                {
                    "id": f"s{len(S) + 1}",
                    "name": name,
                    "agent": agent,
                    "tool": tool,
                    "description": description,
                    "risk_level": risk.value,
                    "requires_approval": needs,
                    "depends_on": depends_on or [],
                }
            )

        if intent == "sell_products":
            step(
                "Load business context",
                "supervisor",
                "get_business_profile",
                "Load profile, policies and catalog",
            )
            step(
                "Check inventory",
                "inventory",
                "check_inventory",
                "Verify stock for promoted products",
                ["s1"],
            )
            step(
                "Audience research",
                "marketing",
                "get_customer_segments",
                "Pick the best segment for the location",
                ["s1"],
            )
            step(
                "Draft campaign",
                "marketing",
                "create_campaign_draft",
                "Create campaign concept, channel content and budget split",
                ["s2", "s3"],
                {
                    "discount_percent": slots.get("discount_percent", 0),
                    "budget": slots.get("budget", 0),
                },
            )
            step(
                "Lead capture plan",
                "sales",
                "create_followup_task",
                "Set up follow-ups for campaign inquiries",
                ["s4"],
            )
            step(
                "Quality review",
                "quality",
                None,
                "Check claims, discount limits and stock consistency",
                ["s4"],
            )
            step(
                "Publish campaign",
                "marketing",
                "publish_campaign",
                "Activate the campaign and spend budget",
                ["s6"],
                {
                    "budget": slots.get("budget", 0),
                    "discount_percent": slots.get("discount_percent", 0),
                },
            )
            if "email" in slots.get("channels", []):
                step(
                    "Email existing customers",
                    "marketing",
                    "send_bulk_email",
                    "Email blast to the target segment",
                    ["s7"],
                )
            step(
                "Track KPIs",
                "analytics",
                "generate_kpi_report",
                "Measure leads, conversions and cost per lead",
                ["s7"],
            )
        elif intent == "lead_generation":
            step(
                "Capture leads",
                "sales",
                "list_leads",
                "Collect new leads from forms/chat/campaigns",
            )
            step(
                "Enrich & qualify",
                "sales",
                "update_crm_lead",
                "BANT qualification and 0-100 scoring",
                ["s1"],
            )
            step(
                "Route leads",
                "sales",
                None,
                "Hot -> sales rep, warm -> nurture, cold -> archive",
                ["s2"],
            )
            step(
                "Schedule follow-ups",
                "sales",
                "create_followup_task",
                "Personalized follow-up tasks",
                ["s3"],
            )
            step(
                "Contact hot leads",
                "sales",
                "send_email",
                "Personal email to each hot lead",
                ["s4"],
            )
            step(
                "Track KPIs",
                "analytics",
                "generate_kpi_report",
                "Lead response time and conversion",
                ["s5"],
            )
        elif intent == "support_resolution":
            step("Classify tickets", "support", None, "Intent + urgency classification")
            step(
                "Retrieve knowledge",
                "support",
                "search_knowledge",
                "Search policies and FAQs",
                ["s1"],
            )
            step(
                "Draft replies",
                "support",
                "draft_customer_reply",
                "Grounded, policy-compliant drafts",
                ["s2"],
            )
            step(
                "Quality review",
                "quality",
                None,
                "No unauthorized refund promises",
                ["s3"],
            )
            step(
                "Send or escalate",
                "support",
                "send_email",
                "Auto-send low risk, escalate high risk",
                ["s4"],
            )
        elif intent in ("executive_report", "inventory_check"):
            step(
                "Collect metrics",
                "analytics",
                "generate_kpi_report",
                "Compute KPIs from business data",
            )
            if intent == "inventory_check":
                step(
                    "Stock review",
                    "inventory",
                    "list_products",
                    "Find low-stock and slow-moving items",
                    ["s1"],
                )
            step(
                "Detect anomalies",
                "analytics",
                None,
                "Z-score anomaly detection on KPI history",
                ["s1"],
            )
            step(
                "Executive summary",
                "analytics",
                None,
                "Plain-language summary + recommendations",
                ["s2"],
            )
        elif intent == "launch_business":
            step(
                "Review profile",
                "onboarding",
                "get_business_profile",
                "Check onboarding completeness",
            )
            step(
                "Generate blueprint",
                "onboarding",
                None,
                "Business Operating Blueprint",
                ["s1"],
            )
        return S

    def build_plan(
        self, intent: str, slots: dict, context: AgentContext, questions: list[dict]
    ) -> dict:
        steps = self._steps(intent, slots, context)
        risk = classify_plan(steps)
        agents = sorted({s["agent"] for s in steps})
        tools = sorted({s["tool"] for s in steps if s["tool"]})
        approval_tools = sorted(
            {s["tool"] for s in steps if s["tool"] and s["requires_approval"]}
        )
        must_not = ["charge_payment", "delete_records"]
        if "send_bulk_email" not in tools:
            must_not.append("send_bulk_email")
        if intent != "support_resolution":
            must_not.append("issue_refund")

        # ~ tokens per agent step, priced with the active engine + an LLM-equivalent
        in_tok, out_tok = 900 * len(steps), 350 * len(steps)
        duration = slots.get("duration_days") or {
            "sell_products": 14,
            "lead_generation": 7,
        }.get(intent, 1)
        assumptions = []
        if intent == "sell_products":
            if "channels" not in slots:
                assumptions.append(
                    "Channels default to the target segment's preferred channels"
                )
            if "duration_days" not in slots:
                assumptions.append("Campaign runs for 14 days")
            if "product_ids" not in slots:
                assumptions.append("Promote the top in-stock products by margin")
            if "discount_percent" not in slots:
                assumptions.append(
                    f"Discount stays within the {context.policies.get('max_discount_percent', 20)}% policy limit"
                )

        summary = {
            "sell_products": f"Run a {duration}-day campaign"
            + (f" in {slots['location']}" if slots.get("location") else "")
            + (
                f" with a budget of {slots['budget']:,.0f} {slots.get('currency', context.currency)}"
                if slots.get("budget")
                else ""
            ),
            "lead_generation": "Capture, qualify, score and follow up on leads",
            "support_resolution": "Classify, answer and escalate customer support tickets",
            "executive_report": "Compile KPIs, anomalies and recommendations",
            "inventory_check": "Review stock levels, margins and restock needs",
            "launch_business": "Review onboarding data and generate the operating blueprint",
        }.get(intent, "Clarify the goal before planning")

        return {
            "intent": intent,
            "workflow": INTENT_TO_WORKFLOW.get(intent),
            "summary": summary,
            "steps": steps,
            "required_agents": agents,
            "required_tools": tools,
            "requires_approval": approval_tools,
            "must_not_execute": must_not,
            "risk_level": risk.value,
            # Residual risk: approval-gated steps are mitigated by human review.
            "residual_risk": (
                RiskLevel.max(
                    (
                        RiskLevel(s["risk_level"])
                        if not s["requires_approval"]
                        else RiskLevel.MEDIUM
                    )
                    for s in steps
                ).value
                if steps
                else "low"
            ),
            "estimated_cost": {
                "compute_usd": estimate_cost(in_tok, out_tok, "heuristic"),
                "llm_equivalent_usd": estimate_cost(in_tok, out_tok, "gpt-4.1-mini"),
                "estimated_tokens": in_tok + out_tok,
                "budget_allocated": slots.get("budget", 0),
                "currency": slots.get("currency", context.currency),
            },
            "estimated_duration_days": duration,
            "kpis": INTENT_KPIS.get(intent, []),
            "assumptions": assumptions,
            "clarifying_questions": questions,
            "slots": slots,
            "plan_valid": intent != "unknown"
            and not any(q["blocking"] for q in questions),
        }

    async def run(self, task, context):
        text = task.get("goal", "")
        injection = detect_prompt_injection(text)
        if injection.is_injection:
            return AgentResult(
                agent=self.name,
                success=False,
                error="prompt_injection_detected",
                output={"injection": injection.matched},
                confidence=0.0,
            )
        intent, confidence = await self.classify_intent(text)
        if task.get("intent_override"):
            intent = task["intent_override"]
        slots = extract_slots(text, context)
        slots.update(
            {
                k: v
                for k, v in (task.get("answers") or {}).items()
                if v not in (None, "")
            }
        )
        if isinstance(slots.get("budget"), str):
            parsed = extract_budget(slots["budget"], context.currency) or (None, None)
            if parsed[0]:
                slots["budget"], slots["currency"] = parsed
            else:
                slots.pop("budget")
        if isinstance(slots.get("channels"), str):
            slots["channels"] = [
                c.strip().lower()
                for c in re.split(r"[,/ ]+", slots["channels"])
                if c.strip()
            ]
        if slots.get("product") and "product_ids" not in slots:
            extra = extract_slots(str(slots["product"]), context)
            if extra.get("product_ids"):
                slots["product_ids"], slots["product_names"] = (
                    extra["product_ids"],
                    extra["product_names"],
                )
            elif str(slots["product"]).lower() in ("all", "all products", "everything"):
                slots["products_scope"] = "all"
        if slots.get("product_ids") or slots.get("products_scope") == "all":
            slots.pop("product", None)
        if (
            slots.get("target_customer") is None
            and slots.get("target_segment") is None
            and task.get("answers", {}).get("target_customer")
        ):
            slots["target_customer"] = task["answers"]["target_customer"]

        blocking, optional = self.missing_slots(intent, slots, context)
        questions = [
            {"slot": s, "question": QUESTIONS[s], "blocking": True} for s in blocking
        ]
        questions += [
            {"slot": s, "question": QUESTIONS[s], "blocking": False} for s in optional
        ]
        plan = self.build_plan(intent, slots, context, questions)
        return AgentResult(
            agent=self.name,
            output={
                "intent": intent,
                "intent_confidence": confidence,
                "slots": slots,
                "plan": plan,
                "needs_clarification": bool(blocking),
            },
            confidence=confidence,
        )
