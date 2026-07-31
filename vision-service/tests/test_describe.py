from __future__ import annotations


# ── Auth ──────────────────────────────────────────────────────────────
def test_describe_requires_api_key(client, png_base64):
    resp = client.post("/api/vision/describe/json", json={"image": png_base64})
    assert resp.status_code == 401


def test_describe_rejects_wrong_api_key(client, png_base64):
    resp = client.post(
        "/api/vision/describe/json",
        json={"image": png_base64},
        headers={"X-API-Key": "wrong"},
    )
    assert resp.status_code == 401


# ── JSON (base64) path ──────────────────────────────────────────────────
def test_describe_json(client, auth_headers, png_base64):
    resp = client.post(
        "/api/vision/describe/json",
        json={"image": png_base64, "prompt": "focus on colors"},
        headers=auth_headers,
    )
    assert resp.status_code == 200

    body = resp.json()
    assert "focus on colors" in body["description"]
    assert body["provider"] == "fake"


def test_describe_json_invalid_base64(client, auth_headers):
    resp = client.post(
        "/api/vision/describe/json",
        json={"image": "!!!not-base64!!!"},
        headers=auth_headers,
    )
    # preprocessing raises ValidationError → 422
    assert resp.status_code == 422
    assert "error" in resp.json()


# ── Multipart (file upload) path ────────────────────────────────────────
def test_describe_upload(client, auth_headers, png_bytes):
    resp = client.post(
        "/api/vision/describe",
        files={"file": ("test.png", png_bytes, "image/png")},
        data={"prompt": "hello"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["provider"] == "fake"


def test_describe_upload_rejects_non_image(client, auth_headers):
    resp = client.post(
        "/api/vision/describe",
        files={"file": ("test.txt", b"just some text", "text/plain")},
        headers=auth_headers,
    )
    # Not a decodable image → 415
    assert resp.status_code == 415
