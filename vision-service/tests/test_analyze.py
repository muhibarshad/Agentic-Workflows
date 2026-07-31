from __future__ import annotations


def test_analyze_json(client, auth_headers, png_base64):
    resp = client.post(
        "/api/vision/analyze/json",
        json={"image": png_base64, "question": "what is happening?"},
        headers=auth_headers,
    )
    assert resp.status_code == 200

    body = resp.json()
    assert "what is happening?" in body["answer"]
    assert body["provider"] == "fake"


def test_analyze_requires_question(client, auth_headers, png_base64):
    resp = client.post(
        "/api/vision/analyze/json",
        json={"image": png_base64},  # question missing
        headers=auth_headers,
    )
    # Pydantic validation error → 422
    assert resp.status_code == 422


def test_analyze_upload(client, auth_headers, png_bytes):
    resp = client.post(
        "/api/vision/analyze",
        files={"file": ("test.png", png_bytes, "image/png")},
        data={"question": "how many objects?"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert "how many objects?" in resp.json()["answer"]
