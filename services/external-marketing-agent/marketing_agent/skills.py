"""Deterministic marketing skills (offline, no external API)."""

from __future__ import annotations

SEASONS = {
    1: "New Year",
    2: "Spring",
    3: "Ramadan",
    4: "Eid",
    5: "Summer",
    6: "Summer",
    7: "Monsoon",
    8: "Independence Day",
    9: "Back to School",
    10: "Autumn",
    11: "Black Friday",
    12: "Winter",
}


def campaign_concept(data: dict) -> dict:
    from datetime import date

    business = data.get("business_name") or "Your brand"
    products = data.get("products") or ["our bestsellers"]
    location = data.get("location") or "your city"
    audience = data.get("audience") or "local shoppers"
    budget = float(data.get("budget") or 0)
    season = SEASONS[date.today().month]
    hero = products[0]
    return {
        "concept": f"{season} Glow-Up: {business} brings {hero} to {audience} in {location}",
        "big_idea": f"Make {hero} the everyday essential for {audience} this {season}.",
        "hooks": [
            f"Why {location} loves {hero}",
            f"{season} self-care starts here",
            f"Real results, honest prices — {business}",
        ],
        "recommended_channels": (
            ["instagram", "whatsapp"]
            if budget < 100_000
            else ["instagram", "facebook", "tiktok", "whatsapp"]
        ),
        "budget_note": "Front-load 60% of spend in week one, then retarget engagers.",
        "skill": "campaign_concept",
    }


def content_generation(data: dict) -> dict:
    product = (data.get("products") or ["our product"])[0]
    return {
        "posts": [
            f"✨ Meet {product}. Your new favourite.",
            f"{product}: crafted for everyday confidence.",
            f"Limited stock — order {product} today!",
        ],
        "skill": "content_generation",
    }


def audience_research(data: dict) -> dict:
    location = data.get("location") or "the target city"
    return {
        "segments": [
            {
                "name": "Young professionals",
                "age": "24-34",
                "channels": ["instagram", "linkedin"],
                "location": location,
            },
            {
                "name": "University students",
                "age": "18-24",
                "channels": ["tiktok", "instagram"],
                "location": location,
            },
            {
                "name": "Busy parents",
                "age": "30-45",
                "channels": ["facebook", "whatsapp"],
                "location": location,
            },
        ],
        "skill": "audience_research",
    }


SKILLS = {
    "campaign_concept": campaign_concept,
    "content_generation": content_generation,
    "audience_research": audience_research,
}
