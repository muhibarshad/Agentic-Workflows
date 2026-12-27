"""Canonical hashing + HMAC helpers shared by approvals, audit and idempotency."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any


def canonical_json(value: Any) -> str:
    """Stable JSON: sorted keys, no whitespace, non-JSON types stringified."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def sha256_hex(value: str | bytes) -> str:
    if isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()


def hash_arguments(arguments: dict) -> str:
    return sha256_hex(canonical_json(arguments))


def hmac_sign(key: str, message: str) -> str:
    return hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()


def hmac_verify(key: str, message: str, signature: str | None) -> bool:
    if not signature:
        return False
    return hmac.compare_digest(hmac_sign(key, message), signature)


def to_jsonable(value: Any) -> Any:
    """Round-trip through JSON so state snapshots are always serializable."""
    return json.loads(json.dumps(value, default=str))
