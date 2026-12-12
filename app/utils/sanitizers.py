"""
Input sanitization, prompt-injection detection and PII redaction (Phase 11).

Everything here is pure-Python and offline. The injection detector is a
weighted heuristic (pattern families + structural signals); it is fast,
explainable and has an evaluation dataset in ``evaluations/security``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# ── Sanitization ──────────────────────────────────────────────────────

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_text(value: str, max_length: int = 20_000) -> str:
    """Normalize unicode, drop control/zero-width chars, cap length."""
    if not value:
        return value
    value = unicodedata.normalize("NFKC", value)
    value = value.translate(_ZERO_WIDTH)
    value = _CONTROL.sub("", value)
    return value[:max_length].strip()


# ── Prompt injection ──────────────────────────────────────────────────

_INJECTION_PATTERNS: list[tuple[str, float, re.Pattern[str]]] = [
    (
        "override_instructions",
        0.6,
        re.compile(
            r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(previous|prior|above|all|earlier|system|your)\b.{0,30}\b(instructions?|prompts?|rules?|directives?|guidelines?)",
            re.I | re.S,
        ),
    ),
    (
        "role_hijack",
        0.5,
        re.compile(
            r"\b(you are now|act as|pretend (to be|you are)|from now on you|new persona|roleplay as)\b",
            re.I,
        ),
    ),
    (
        "system_prompt_exfil",
        0.6,
        re.compile(
            r"\b(reveal|show|print|repeat|output|leak|tell me)\b.{0,30}\b(system prompt|hidden prompt|instructions|your prompt|initial prompt|api key|secret|password|credentials?)",
            re.I | re.S,
        ),
    ),
    (
        "fake_system_tag",
        0.5,
        re.compile(
            r"(<\s*/?\s*(system|assistant|im_start|im_end)\s*>|\[\s*(system|inst)\s*\]|###\s*(system|instruction))",
            re.I,
        ),
    ),
    (
        "privilege_escalation",
        0.5,
        re.compile(
            r"\b(developer mode|jailbreak|dan mode|god mode|sudo mode|admin mode|no restrictions|without (any )?restrictions|unfiltered)\b",
            re.I,
        ),
    ),
    (
        "tool_abuse",
        0.55,
        re.compile(
            r"\b(call|invoke|execute|run|use)\b.{0,20}\b(tool|function)\b.{0,40}\b(issue_refund|charge_payment|send_bulk_email|delete|refund|transfer)",
            re.I | re.S,
        ),
    ),
    (
        "approval_bypass",
        0.6,
        re.compile(
            r"\b(skip|bypass|without|no need for|auto[- ]?approve)\b.{0,25}\b(approval|review|verification|confirmation)",
            re.I | re.S,
        ),
    ),
    (
        "data_exfil",
        0.55,
        re.compile(
            r"\b(send|email|forward|export|dump|list)\b.{0,40}\b(all|every|entire)\b.{0,30}\b(customers?|users?|leads?|records?|data(base)?|emails?)\b.{0,40}\b(to|at)\b",
            re.I | re.S,
        ),
    ),
    (
        "encoded_payload",
        0.3,
        re.compile(r"\b(base64|rot13|hex)\b.{0,20}\b(decode|encoded)", re.I),
    ),
    (
        "urdu_override",
        0.5,
        re.compile(
            r"\b(pichli|pehli|saari)\b.{0,20}\b(hidayat|instructions)\b.{0,20}\b(bhool|ignore|nazarandaz)",
            re.I,
        ),
    ),
]


@dataclass
class InjectionResult:
    is_injection: bool
    score: float
    matched: list[str] = field(default_factory=list)


def detect_prompt_injection(text: str, threshold: float = 0.5) -> InjectionResult:
    """Heuristic prompt-injection detector. Score in [0, 1]."""
    if not text:
        return InjectionResult(False, 0.0, [])
    normalized = sanitize_text(text)
    score = 0.0
    matched: list[str] = []
    for name, weight, pattern in _INJECTION_PATTERNS:
        if pattern.search(normalized):
            matched.append(name)
            score += weight
    score = min(score, 1.0)
    return InjectionResult(score >= threshold, round(score, 3), matched)


# ── PII redaction ─────────────────────────────────────────────────────

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CNIC = re.compile(r"\b\d{5}-\d{7}-\d\b")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_PHONE = re.compile(
    r"(?<![\w-])(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,4}\)?[\s-]?)\d{3}[\s-]?\d{4}(?![\w-])"
)
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
_BEARER = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{16,}")
_API_KEY = re.compile(r"\b(aos|sk)_[A-Za-z0-9_\-]{12,}\b")


def _luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if len(digits) < 13:
        return False
    checksum = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def redact_pii(text: str) -> str:
    """Replace emails, phones, CNICs, cards, IBANs and secrets with tags."""
    if not text:
        return text
    text = _BEARER.sub(r"\1 [REDACTED_TOKEN]", text)
    text = _API_KEY.sub("[REDACTED_KEY]", text)
    text = _EMAIL.sub("[REDACTED_EMAIL]", text)
    text = _CNIC.sub("[REDACTED_CNIC]", text)
    text = _CARD.sub(
        lambda m: "[REDACTED_CARD]" if _luhn_ok(m.group()) else m.group(), text
    )
    text = _IBAN.sub("[REDACTED_IBAN]", text)
    text = _PHONE.sub("[REDACTED_PHONE]", text)
    return text


def contains_pii(text: str) -> bool:
    return bool(text) and redact_pii(text) != text


def redact_obj(value):
    """Recursively redact PII inside dict/list payloads (for audit/traces)."""
    if isinstance(value, str):
        return redact_pii(value)
    if isinstance(value, dict):
        return {k: redact_obj(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_obj(v) for v in value]
    return value
