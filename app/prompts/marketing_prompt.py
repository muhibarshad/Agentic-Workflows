"""Marketing agent prompts + offline content templates (Phase 5)."""

SYSTEM_PROMPT = """You are the AetherOS Marketing Agent. Create campaign concepts,
audience targeting and channel content grounded ONLY in the business profile,
catalog and policies. Never exceed the discount limit. Never make medical,
guaranteed or unverifiable claims."""

TONE_OPENERS = {
    "friendly": "Hey $audience! 👋",
    "professional": "Dear $audience,",
    "luxury": "Discover something exceptional, $audience.",
    "playful": "Psst, $audience… 🎉",
}

CHANNEL_TEMPLATES = {
    "instagram": "$opener $product_line is here in $location! $offer_line ✨ Tap the link in bio to shop. #$hashtag",
    "facebook": "$opener Looking for $product_line? $business brings it to $location. $offer_line Order today — limited stock!",
    "whatsapp": "$opener This is $business. $product_line now available in $location. $offer_line Reply YES to order.",
    "email": "Subject: $offer_subject\n\n$opener\n\nWe're excited to share $product_line with our customers in $location. $offer_line\n\nShop now and let us know if you have any questions.\n\n— Team $business",
    "tiktok": "POV: you found $product_line in $location 😍 $offer_line #$hashtag",
    "google": "$product_line | $business | $offer_line Shop in $location",
    "sms": "$business: $product_line in $location. $offer_line Reply STOP to opt out.",
    "youtube": "$opener Meet $product_line from $business. $offer_line",
    "website": "$product_line — now available in $location. $offer_line",
    "linkedin": "$business is bringing $product_line to $location. $offer_line",
}

CHANNEL_WEIGHTS = {
    "instagram": 0.35,
    "facebook": 0.25,
    "tiktok": 0.2,
    "google": 0.25,
    "youtube": 0.2,
    "whatsapp": 0.1,
    "email": 0.05,
    "sms": 0.05,
    "website": 0.05,
    "linkedin": 0.2,
}

DEFAULT_CHANNELS_BY_INDUSTRY = {
    "ecommerce": ["instagram", "facebook", "whatsapp"],
    "beauty": ["instagram", "tiktok", "whatsapp"],
    "retail": ["facebook", "instagram", "whatsapp"],
    "food_and_beverage": ["instagram", "whatsapp", "facebook"],
    "services": ["facebook", "google", "whatsapp"],
    "healthcare": ["facebook", "google", "whatsapp"],
    "manufacturing": ["linkedin", "email", "whatsapp"],
}
