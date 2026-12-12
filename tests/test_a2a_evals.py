"""Phase 10 evaluations + Phase 12 A2A interoperability."""

import sys
from pathlib import Path

import httpx
import pytest

pytestmark = pytest.mark.asyncio

EXT_DIR = Path(__file__).resolve().parents[1] / "services" / "external-marketing-agent"


async def test_evaluation_suites_pass():
    from app.evaluations.runner import run_all

    report = await run_all(write_reports=False)
    failing = {n: s["targets"] for n, s in report["suites"].items() if not s["passed"]}
    assert report["passed"], failing
    assert report["suites"]["support"]["metrics"]["intent_accuracy"] >= 0.85


async def test_agent_card_is_valid(client):
    from app.a2a.agent_card import validate_agent_card

    card = (await client.get("/.well-known/agent-card.json")).json()
    validate_agent_card(card)
    assert {s["id"] for s in card["skills"]} >= {"support_triage", "lead_scoring"}


async def test_rejects_malformed_card():
    from app.a2a.agent_card import CardValidationError, validate_agent_card

    with pytest.raises(CardValidationError):
        validate_agent_card({"name": "x", "url": "http://a", "skills": []})


async def test_a2a_inbound_requires_scoped_key(client, glow):
    h = glow["headers"]
    msg = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "messageId": "m1",
                "parts": [
                    {
                        "kind": "data",
                        "data": {
                            "skill": "support_triage",
                            "message": "Where is my order?",
                        },
                    }
                ],
            }
        },
    }
    nokey = (
        await client.post(
            "/api/workspace/api-keys",
            json={"name": "read-only", "scopes": ["tools:read"]},
            headers=h,
        )
    ).json()["key"]
    assert (
        await client.post("/a2a", json=msg, headers={"X-API-Key": nokey})
    ).status_code == 403
    key = (
        await client.post(
            "/api/workspace/api-keys",
            json={"name": "a2a", "scopes": ["a2a"]},
            headers=h,
        )
    ).json()["key"]
    res = (await client.post("/a2a", json=msg, headers={"X-API-Key": key})).json()[
        "result"
    ]
    assert res["status"]["state"] == "completed"
    assert res["artifacts"][0]["parts"][0]["data"]["intent"] == "order_status"
    got = (
        await client.post(
            "/a2a",
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tasks/get",
                "params": {"id": res["id"]},
            },
            headers={"X-API-Key": key},
        )
    ).json()
    assert got["result"]["id"] == res["id"]


async def test_external_agent_round_trip_and_fallback(client, glow):
    sys.path.insert(0, str(EXT_DIR))
    import marketing_agent.main as ext
    from marketing_agent.main import API_KEY
    from marketing_agent.main import app as ext_app

    from app.a2a.adapter import A2AClient, A2AError, breaker, register_test_transport

    base = "http://external-marketing.internal"
    ext.PUBLIC_URL = base
    register_test_transport(base, httpx.ASGITransport(app=ext_app))
    try:
        client_ = A2AClient(base, API_KEY, transport=httpx.ASGITransport(app=ext_app))
        card = await client_.fetch_card()
        assert card["name"] == "ExternalMarketingAgent"
        result = await client_.run_skill(
            "campaign_concept", {"products": ["Vitamin C Serum"], "location": "Lahore"}
        )
        assert "Vitamin C Serum" in result["concept"]

        r = await client.post(
            "/api/a2a/agents",
            json={"base_url": base, "api_key": API_KEY},
            headers=glow["headers"],
        )
        assert r.status_code == 201, r.text
        test = (
            await client.post(
                f"/api/a2a/agents/{r.json()['id']}/test", headers=glow["headers"]
            )
        ).json()
        assert test["ok"] is True

        bad = A2AClient(
            base, "wrong-key", transport=httpx.ASGITransport(app=ext_app), retries=0
        )
        with pytest.raises(A2AError):
            await bad.run_skill("campaign_concept", {})
    finally:
        register_test_transport(base, None)
        breaker.success(base)
