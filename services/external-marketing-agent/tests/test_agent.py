import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from marketing_agent.main import API_KEY, app  # noqa: E402

client = TestClient(app)


def test_card():
    card = client.get("/.well-known/agent-card.json").json()
    assert card["name"] == "ExternalMarketingAgent"
    assert {s["id"] for s in card["skills"]} == {
        "campaign_concept",
        "content_generation",
        "audience_research",
    }


def test_auth_required():
    assert (
        client.post(
            "/", json={"jsonrpc": "2.0", "id": 1, "method": "message/send"}
        ).status_code
        == 401
    )


def test_campaign_concept_round_trip():
    body = {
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
                            "skill": "campaign_concept",
                            "products": ["Serum"],
                            "location": "Lahore",
                        },
                    }
                ],
            }
        },
    }
    res = client.post("/", json=body, headers={"X-API-Key": API_KEY}).json()["result"]
    assert res["status"]["state"] == "completed"
    assert "Serum" in res["artifacts"][0]["parts"][0]["data"]["concept"]
    got = client.post(
        "/",
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tasks/get",
            "params": {"id": res["id"]},
        },
        headers={"X-API-Key": API_KEY},
    ).json()
    assert got["result"]["id"] == res["id"]
