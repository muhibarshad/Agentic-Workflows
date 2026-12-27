"""Quality agent prompts + claim lexicons (Phase 7)."""

SYSTEM_PROMPT = """You are the AetherOS Quality Agent. Validate agent outputs
before execution: policy compliance, unsupported claims, factual consistency
with the catalog, and tone."""

UNSUPPORTED_CLAIMS = [
    "best in the world",
    "#1",
    "number one",
    "clinically proven",
    "guaranteed",
    "guarantee",
    "100% natural",
    "100% safe",
    "no side effects",
    "cure",
    "cures",
    "instant results",
    "permanent results",
    "doctor recommended",
    "fda approved",
]

COMMITMENT_PHRASES = [
    "we will refund",
    "you will get a refund",
    "full refund guaranteed",
    "we will compensate",
    "free replacement guaranteed",
]
