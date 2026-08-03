from __future__ import annotations

from app.config import settings


def test_health_ok(client):
    """Health endpoint auth-free hai aur config snapshot deta hai."""
    resp = client.get("/health")
    assert resp.status_code == 200

    body = resp.json()
    assert body["status"] == "ok"
    assert "providers" in body
    assert set(body["providers"]) == {"describe", "analyze", "detect"}
    assert body["local_detector_model"] == settings.local_detector_model
