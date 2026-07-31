from __future__ import annotations


def test_detect_json(client, auth_headers, png_base64):
    resp = client.post(
        "/api/vision/detect/json",
        json={"image": png_base64, "labels": ["person", "car"]},
        headers=auth_headers,
    )
    assert resp.status_code == 200

    body = resp.json()
    assert body["count"] == 1
    assert body["detections"][0]["label"] == "person"
    assert body["detections"][0]["box"] == [1.0, 2.0, 3.0, 4.0]
    assert body["image_size"] == {"width": 4, "height": 4}


def test_detect_requires_labels(client, auth_headers, png_base64):
    resp = client.post(
        "/api/vision/detect/json",
        json={"image": png_base64, "labels": []},  # empty → min_length=1 fails
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_detect_upload_multiple_labels(client, auth_headers, png_bytes):
    # Multipart mein repeated `labels` field = list
    resp = client.post(
        "/api/vision/detect",
        files={"file": ("test.png", png_bytes, "image/png")},
        data={"labels": ["person", "dog"]},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["provider"] == "fake"


def test_detect_requires_api_key(client, png_base64):
    resp = client.post(
        "/api/vision/detect/json",
        json={"image": png_base64, "labels": ["person"]},
    )
    assert resp.status_code == 401
