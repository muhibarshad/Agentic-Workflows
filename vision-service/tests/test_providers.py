from __future__ import annotations

from app.providers.openai_vision import OpenAIVisionProvider


# ── OpenAI detection JSON parsing (pure, no network) ────────────────────
def test_parse_detections_filters_below_threshold():
    raw = (
        '{"detections": ['
        '{"label": "person", "confidence": 0.9, "box": [1, 2, 3, 4]},'
        '{"label": "car", "confidence": 0.1, "box": [5, 6, 7, 8]}'
        "]}"
    )
    out = OpenAIVisionProvider._parse_detections(raw, threshold=0.5)
    assert len(out) == 1
    assert out[0].label == "person"
    assert out[0].box == [1.0, 2.0, 3.0, 4.0]


def test_parse_detections_skips_malformed_box():
    raw = '{"detections": [{"label": "x", "confidence": 0.9, "box": [1, 2]}]}'
    out = OpenAIVisionProvider._parse_detections(raw, threshold=0.0)
    assert out == []


def test_parse_detections_handles_non_json():
    out = OpenAIVisionProvider._parse_detections("not json", threshold=0.0)
    assert out == []


# ── Local detector box parser (pure, no model) ──────────────────────────
def test_local_parse_boxes_scales_to_pixels():
    from app.model.inference import _parse_boxes

    # <box><x1><y1><x2><y2></box> with coords normalized to [0, 1000]
    answer = "person <box><0><0><500><1000></box>"
    boxes = _parse_boxes(answer, labels=["person"], image_width=200, image_height=100)
    assert len(boxes) == 1
    assert boxes[0].label == "person"
    assert boxes[0].confidence == 1.0
    # 500/1000*200 = 100 ; 1000/1000*100 = 100
    assert boxes[0].box == [0.0, 0.0, 100.0, 100.0]


def test_local_parse_boxes_empty_when_no_matches():
    from app.model.inference import _parse_boxes

    boxes = _parse_boxes("no boxes here", labels=["cat"], image_width=10, image_height=10)
    assert boxes == []


# ── HF Space raw-text parser (pure, no network) ─────────────────────────
def test_hf_space_parse_ref_boxes():
    from app.providers.hf_space import _parse_ref_boxes

    # NVIDIA output format: <ref>label</ref><box><x1><y1><x2><y2></box>
    raw = (
        "<ref>sushi</ref><box><240><480><620><940></box> and "
        "<ref>book</ref><box><50><120><400><380></box>"
    )
    dets = _parse_ref_boxes(raw, labels=["sushi", "book"], image_width=1000, image_height=1000)
    assert len(dets) == 2
    assert dets[0].label == "sushi"
    assert dets[0].confidence == 1.0
    assert dets[0].box == [240.0, 480.0, 620.0, 940.0]
    assert dets[1].label == "book"


def test_hf_space_parse_falls_back_to_plain_boxes():
    from app.providers.hf_space import _parse_ref_boxes

    raw = "<box><0><0><500><1000></box>"  # no <ref> label
    dets = _parse_ref_boxes(raw, labels=["person"], image_width=200, image_height=100)
    assert len(dets) == 1
    assert dets[0].label == "person"
    assert dets[0].box == [0.0, 0.0, 100.0, 100.0]


def test_hf_space_extract_raw_text_from_tuple():
    from app.providers.hf_space import _extract_raw_text

    result = (None, None, {"success": True, "raw_text": "<ref>x</ref><box><1><2><3><4></box>"})
    assert "box" in _extract_raw_text(result)


def test_hf_space_extract_raw_text_raises_on_error():
    import pytest

    from app.core.exceptions import ExternalServiceError
    from app.providers.hf_space import _extract_raw_text

    with pytest.raises(ExternalServiceError):
        _extract_raw_text((None, None, {"success": False, "error": "GPU busy"}))
