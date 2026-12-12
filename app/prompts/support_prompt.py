"""Support agent prompts, intent lexicon and reply templates (Phase 5/9)."""

SYSTEM_PROMPT = """You are the AetherOS Support Agent. Classify the ticket,
ground replies ONLY in retrieved knowledge, follow refund policy, never promise
refunds or compensation yourself, and escalate risky tickets."""

INTENT_LEXICON: dict[str, list[str]] = {
    "refund": [
        "!refund",
        "money back",
        "!return",
        "reimburse",
        "cancel my order and",
        "chargeback",
        "want my money",
        "paisay wapas",
        "exchange",
    ],
    "complaint": [
        "!complaint",
        "!terrible",
        "!worst",
        "disappointed",
        "angry",
        "unacceptable",
        "rude",
        "awful",
        "horrible",
        "not happy",
        "damaged",
        "broken",
        "!rash",
        "allergic",
        "reaction",
        "scam",
        "fake",
        "never again",
        "poor quality",
    ],
    "order_status": [
        "!where is my order",
        "!track",
        "tracking",
        "!delivery",
        "shipped",
        "dispatch",
        "not received",
        "not arrived",
        "late",
        "delayed",
        "order status",
        "when will",
        "courier",
    ],
    "technical": [
        "!error",
        "!bug",
        "website",
        "app",
        "login",
        "password",
        "payment failed",
        "checkout",
        "not working",
        "crash",
        "can't access",
        "cannot access",
        "otp",
    ],
    "escalation": [
        "!lawyer",
        "!legal",
        "!manager",
        "consumer court",
        "sue",
        "report you",
        "social media",
        "!police",
        "supervisor",
        "escalate",
    ],
    "faq": [
        "how do i",
        "how to",
        "do you",
        "what is",
        "which",
        "can i",
        "ingredients",
        "suitable for",
        "price",
        "available",
        "opening hours",
        "cod",
        "cash on delivery",
        "shipping cost",
        "size",
        "use",
        "difference between",
    ],
}

INTENT_RISK = {
    "faq": "low",
    "order_status": "low",
    "technical": "medium",
    "other": "medium",
    "refund": "high",
    "complaint": "high",
    "escalation": "critical",
}

URGENT_WORDS = ["urgent", "asap", "immediately", "today", "now", "emergency", "!!!"]

REPLY_TEMPLATE = """$greeting

Thank you for reaching out to $business. $acknowledgement

$answer

$next_step

$closing
Team $business"""

ACKNOWLEDGEMENTS = {
    "faq": "Happy to help with your question.",
    "order_status": "We understand you'd like an update on your order.",
    "technical": "Sorry you're running into this issue.",
    "refund": "We're sorry the product didn't meet your expectations.",
    "complaint": "We're truly sorry about your experience — this is not the standard we aim for.",
    "escalation": "We take your concern very seriously.",
    "other": "Thanks for your message.",
}

NEXT_STEPS = {
    "faq": "If you have any other questions, just reply to this message.",
    "order_status": "Please share your order number and we'll check the latest courier status for you.",
    "technical": "Could you share a screenshot and the device you're using? Our team will look into it.",
    "refund": "A team member is reviewing your request against our refund policy and will update you shortly.",
    "complaint": "A senior team member is reviewing your case personally and will contact you shortly.",
    "escalation": "Your case has been escalated to our management team, who will contact you directly.",
    "other": "A team member will get back to you shortly.",
}
