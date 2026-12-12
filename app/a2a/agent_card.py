"""Agent card generation (our own card) + validation of external cards."""

from __future__ import annotations

from urllib.parse import urlparse

from pydantic import ValidationError as PydanticValidationError

from app.a2a.schemas import AgentCard, AgentSkill
from app.config import settings

AETHEROS_SKILLS = [
    AgentSkill(
        id="business_goal_planning",
        name="Business goal planning",
        description="Turn a natural-language business goal into a risk-aware plan.",
        tags=["planning", "strategy"],
        examples=["Sell my products in Lahore with 100k budget"],
    ),
    AgentSkill(
        id="support_triage",
        name="Support triage",
        description="Classify a customer message (intent, urgency, risk) and draft a reply.",
        tags=["support"],
        examples=["Where is my order #123?"],
    ),
    AgentSkill(
        id="lead_scoring",
        name="Lead scoring",
        description="BANT-score and route a sales lead (0-100).",
        tags=["sales", "crm"],
    ),
]


def build_agent_card() -> dict:
    card = AgentCard(
        name="AetherOS",
        description="Agentic Business Operating System — planning, support triage and lead scoring "
        "for small businesses, with human-in-the-loop governance.",
        url=f"{settings.public_base_url.rstrip('/')}/a2a",
        version="1.0.0",
        skills=AETHEROS_SKILLS,
        securitySchemes={
            "apiKey": {"type": "apiKey", "name": "X-API-Key", "in": "header"}
        },
        security=[{"apiKey": []}],
        provider={"organization": "AetherOS"},
    )
    return card.model_dump(mode="json", by_alias=True, exclude_none=True)


class CardValidationError(ValueError):
    pass


def validate_agent_card(data: dict, expected_base_url: str | None = None) -> AgentCard:
    """Reject malformed or suspicious cards (agent impersonation defense)."""
    try:
        card = AgentCard.model_validate(data)
    except PydanticValidationError as exc:
        raise CardValidationError(
            f"Invalid agent card: {exc.errors()[0]['msg']}"
        ) from exc
    url = urlparse(str(card.url))
    if url.scheme != "https":
        local = url.hostname in ("localhost", "127.0.0.1") or (
            url.hostname or ""
        ).endswith(".internal")
        if not (settings.a2a_allow_insecure_http or local):
            raise CardValidationError("Agent endpoint must use HTTPS")
    ids = [s.id for s in card.skills]
    if len(ids) != len(set(ids)):
        raise CardValidationError("Duplicate skill ids in agent card")
    if not card.securitySchemes:
        raise CardValidationError("Agent card must declare an authentication scheme")
    if expected_base_url:
        exp = urlparse(expected_base_url)
        if url.hostname != exp.hostname:
            raise CardValidationError(
                "Agent card URL host does not match the registered base URL"
            )
    return card
