"""Tool argument validation: schema + sanitization + business sanity checks."""

from __future__ import annotations

from pydantic import ValidationError as PydanticValidationError

from app.core.exceptions import ValidationError
from app.tools.registry import ToolSpec
from app.utils.sanitizers import sanitize_text


def _sanitize(value):
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, dict):
        return {k: _sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize(v) for v in value]
    return value


def validate_arguments(spec: ToolSpec, arguments: dict | None) -> tuple[object, dict]:
    """Returns (model_instance, normalized_json_dict) or raises ValidationError."""
    try:
        model = spec.input_model.model_validate(_sanitize(arguments or {}))
    except PydanticValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
        )
        raise ValidationError(
            f"Invalid arguments for '{spec.name}': {details}"
        ) from exc
    return model, model.model_dump(mode="json", exclude_none=True)
