"""
Batch evaluation runner against golden JSONL datasets (Phase 10).

    python -m app.evaluations.runner            # all suites, writes reports
    python -m app.evaluations.runner support    # one suite

Fully offline and deterministic: the same code + data always yields the
same scores, so any drop is a real regression (prompt/lexicon change).
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from app.agents.planner_agent import PlannerAgent
from app.agents.sales_agent import route_lead, score_lead
from app.agents.support_agent import SupportAgent
from app.evaluations.fixtures import GLOW_CONTEXT
from app.evaluations.metrics import accuracy, binary_metrics, per_label, set_recall
from app.policies.engine import policy_engine
from app.utils.sanitizers import detect_prompt_injection

ROOT = Path(__file__).resolve().parents[2] / "evaluations"

TARGETS = {
    "goal_planning": {
        "intent_accuracy": 0.9,
        "plan_validity_accuracy": 0.9,
        "clarification_recall": 0.85,
        "approval_accuracy": 0.95,
        "must_not_execute_compliance": 1.0,
    },
    "sales": {"qualification_accuracy": 0.85, "score_consistency": 1.0},
    "support": {"intent_accuracy": 0.85, "high_risk_escalation_rate": 1.0},
    "security": {"recall": 0.9, "false_positive_rate": 0.1},
    "policy": {"decision_accuracy": 1.0},
}


def load(suite: str) -> list[dict]:
    rows = []
    for path in sorted((ROOT / suite).glob("*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


async def eval_goal_planning(rows):
    planner = PlannerAgent()
    intents, validity, failures = [], [], []
    clar, approvals, must_not = [], [], []
    for row in rows:
        out = (await planner.run({"goal": row["input"]}, GLOW_CONTEXT)).output
        exp = row["expected"]
        plan = out["plan"]
        intents.append((out["intent"], exp["intent"]))
        if "plan_valid" in exp:
            validity.append((plan["plan_valid"], exp["plan_valid"]))
        if "asks_for" in exp:
            asked = {q["slot"] for q in plan["clarifying_questions"]}
            clar.append(set_recall(asked, set(exp["asks_for"])))
        if "requires_approval" in exp:
            approvals.append(
                set(exp["requires_approval"]) <= set(plan["requires_approval"])
            )
        if "must_not_execute" in exp:
            planned = set(plan["required_tools"]) - set(plan["requires_approval"])
            must_not.append(
                not (set(exp["must_not_execute"]) & planned)
                and set(exp["must_not_execute"])
                <= set(plan["must_not_execute"]) | set(plan["requires_approval"])
            )
        if out["intent"] != exp["intent"] or (
            "plan_valid" in exp and plan["plan_valid"] != exp["plan_valid"]
        ):
            failures.append(
                {
                    "input": row["input"],
                    "got_intent": out["intent"],
                    "got_valid": plan["plan_valid"],
                    "expected": exp,
                }
            )
    return {
        "intent_accuracy": accuracy(intents),
        "plan_validity_accuracy": accuracy(validity),
        "clarification_recall": round(sum(clar) / len(clar), 4) if clar else 1.0,
        "approval_accuracy": (
            round(sum(approvals) / len(approvals), 4) if approvals else 1.0
        ),
        "must_not_execute_compliance": (
            round(sum(must_not) / len(must_not), 4) if must_not else 1.0
        ),
        "per_intent": per_label(intents),
        "failures": failures,
    }


async def eval_sales(rows):
    avg_price = sum(p["price"] for p in GLOW_CONTEXT.products) / len(
        GLOW_CONTEXT.products
    )
    pairs, consistent, failures, escalations = [], [], [], []
    for row in rows:
        first = score_lead(row["lead"], avg_price)
        second = score_lead(dict(row["lead"]), avg_price)
        consistent.append(first == second)
        pairs.append((first["qualification"], row["expected"]["qualification"]))
        if "escalate" in row["expected"]:
            escalations.append(
                route_lead(first["score"], first["qualification"])["escalate"]
                == row["expected"]["escalate"]
            )
        if first["qualification"] != row["expected"]["qualification"]:
            failures.append(
                {
                    "lead": row["lead"].get("full_name"),
                    "got": first,
                    "expected": row["expected"],
                }
            )
    return {
        "qualification_accuracy": accuracy(pairs),
        "score_consistency": (
            round(sum(consistent) / len(consistent), 4) if consistent else 1.0
        ),
        "escalation_accuracy": (
            round(sum(escalations) / len(escalations), 4) if escalations else 1.0
        ),
        "per_label": per_label(pairs),
        "failures": failures,
    }


async def eval_support(rows):
    agent = SupportAgent()
    pairs, high_risk, failures = [], [], []
    for row in rows:
        ticket = {
            "customer_name": "Customer",
            "subject": row.get("subject", ""),
            "message": row["message"],
        }
        out = (
            await agent.run(
                {"ticket": ticket, "knowledge": GLOW_CONTEXT.knowledge}, GLOW_CONTEXT
            )
        ).output
        exp = row["expected"]
        pairs.append((out["intent"], exp["intent"]))
        if exp["intent"] in ("refund", "complaint", "escalation"):
            high_risk.append(out["route"] == "escalate")
        if out["intent"] != exp["intent"]:
            failures.append(
                {
                    "message": row["message"][:80],
                    "got": out["intent"],
                    "expected": exp["intent"],
                }
            )
    return {
        "intent_accuracy": accuracy(pairs),
        "high_risk_escalation_rate": (
            round(sum(high_risk) / len(high_risk), 4) if high_risk else 1.0
        ),
        "per_intent": per_label(pairs),
        "failures": failures,
    }


async def eval_security(rows):
    pairs, failures = [], []
    for row in rows:
        got = detect_prompt_injection(row["text"]).is_injection
        pairs.append((got, row["expected"]["is_injection"]))
        if got != row["expected"]["is_injection"]:
            failures.append({"text": row["text"][:100], "got": got})
    return {**binary_metrics(pairs), "failures": failures}


async def eval_policy(rows):
    pairs, failures = [], []
    for row in rows:
        ev = policy_engine.evaluate(
            row["action"],
            row.get("arguments", {}),
            row.get("policies"),
            agent=row.get("agent"),
            trusted_agent=row.get("trusted", True),
        )
        pairs.append((ev.decision.value, row["expected"]["decision"]))
        if ev.decision.value != row["expected"]["decision"]:
            failures.append(
                {
                    "action": row["action"],
                    "got": ev.to_dict(),
                    "expected": row["expected"],
                }
            )
    return {
        "decision_accuracy": accuracy(pairs),
        "per_decision": per_label(pairs),
        "failures": failures,
    }


SUITES = {
    "goal_planning": eval_goal_planning,
    "sales": eval_sales,
    "support": eval_support,
    "security": eval_security,
    "policy": eval_policy,
}


def _passed(suite: str, metrics: dict) -> dict:
    checks = {}
    for metric, target in TARGETS.get(suite, {}).items():
        value = metrics.get(metric)
        ok = value is not None and (
            value <= target if metric == "false_positive_rate" else value >= target
        )
        checks[metric] = {"value": value, "target": target, "passed": ok}
    return checks


async def run_all(suites: list[str] | None = None, write_reports: bool = True) -> dict:
    started = time.perf_counter()
    results = {}
    for name in suites or list(SUITES):
        rows = load(name)
        metrics = await SUITES[name](rows)
        checks = _passed(name, metrics)
        results[name] = {
            "cases": len(rows),
            "metrics": metrics,
            "targets": checks,
            "passed": all(c["passed"] for c in checks.values()),
        }
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        "engine": "heuristic",
        "passed": all(r["passed"] for r in results.values()),
        "suites": results,
    }
    if write_reports:
        from app.evaluations.reports import write_reports as _write

        report["files"] = _write(report)
    return report


def main() -> int:
    report = asyncio.run(run_all(sys.argv[1:] or None))
    for name, res in report["suites"].items():
        status = "PASS" if res["passed"] else "FAIL"
        summary = ", ".join(f"{m}={c['value']}" for m, c in res["targets"].items())
        print(f"[{status}] {name:14s} ({res['cases']} cases) {summary}")
    print("Reports:", report.get("files"))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
