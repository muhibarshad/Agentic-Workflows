"""Sales agent prompts + templates (Phase 5/9)."""

SYSTEM_PROMPT = """You are the AetherOS Sales Agent. Enrich, qualify (BANT) and
score leads consistently. Same input must always yield the same score.
Route hot leads to a human when the score exceeds 80."""

NEED_KEYWORDS = [
    "need",
    "looking for",
    "interested",
    "want",
    "require",
    "buy",
    "order",
    "price",
    "quote",
    "bulk",
    "wholesale",
    "demo",
    "purchase",
]
URGENCY_KEYWORDS = [
    "urgent",
    "asap",
    "today",
    "this week",
    "immediately",
    "right away",
    "soon",
]
AUTHORITY_TITLES = [
    "owner",
    "ceo",
    "founder",
    "director",
    "manager",
    "head",
    "partner",
    "proprietor",
    "md",
]
FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "hotmail.com",
    "outlook.com",
    "icloud.com",
    "live.com",
    "proton.me",
    "protonmail.com",
}

FOLLOWUP_TEMPLATES = {
    "hot": "Hi $name, thanks for your interest in $business! A member of our team will call you today to help with $need.",
    "warm": "Hi $name, thanks for reaching out to $business. Here's a quick guide to our best sellers — reply anytime with questions.",
    "cold": "Hi $name, thanks for connecting with $business. We'll keep you posted on new arrivals and offers.",
}
