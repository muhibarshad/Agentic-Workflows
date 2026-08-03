from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Vision-service configuration loaded from environment variables.

    Design mirrors the main `app/config.py` exactly (explicit env aliases,
    @lru_cache singleton) so both services feel like one codebase.
    """

    # =====================================================
    # Application
    # =====================================================
    app_name: str = Field(default="Vision Service", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=False, alias="DEBUG")

    # =====================================================
    # Server
    # =====================================================
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8001, alias="PORT")

    # =====================================================
    # Authentication (internal shared-secret)
    # Main app aur trusted clients yeh key X-API-Key header mein bhejte hain.
    # =====================================================
    vision_api_key: str = Field(..., alias="VISION_API_KEY")

    # =====================================================
    # OpenAI (Vision / VLM)
    # =====================================================
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    openai_vision_model: str = Field(
        default="gpt-4o",
        alias="OPENAI_VISION_MODEL",
    )

    # =====================================================
    # Provider selection (per-capability, settings-driven factory)
    # "openai" → OpenAI VLM   |   "local" → local open-vocab detector
    # describe/analyze abhi sirf "openai" support karte hain; detect dono.
    # =====================================================
    vision_describe_provider: str = Field(
        default="openai", alias="VISION_DESCRIBE_PROVIDER"
    )
    vision_analyze_provider: str = Field(
        default="openai", alias="VISION_ANALYZE_PROVIDER"
    )
    vision_detect_provider: str = Field(
        default="openai", alias="VISION_DETECT_PROVIDER"
    )

    # =====================================================
    # Local open-vocabulary detector — NVIDIA LocateAnything-3B
    # (https://huggingface.co/nvidia/LocateAnything-3B)
    #
    # Yeh ek grounding VLM hai — transformers + trust_remote_code se load
    # hota hai, BF16 precision pe, aur NVIDIA GPU ke liye optimized hai.
    # Heavy deps `local` extra mein hain: `uv sync --extra local`.
    # Agar torch/transformers/GPU available na ho to loader gracefully
    # None return karta hai (main app ke reranker.py jaisa fallback pattern),
    # aur service phir bhi chalti hai — detect ke liye "openai" provider
    # use ho jata hai.
    # =====================================================
    local_detector_model: str = Field(
        default="nvidia/LocateAnything-3B",
        alias="LOCAL_DETECTOR_MODEL",
    )
    # "auto" → cuda agar available, warna cpu. LocateAnything realistically
    # GPU (Ampere/Hopper/Lovelace/Blackwell) chahti hai — CPU pe load to
    # ho jayegi lekin inference impractically slow hoga.
    local_detector_device: str = Field(
        default="auto",
        alias="LOCAL_DETECTOR_DEVICE",
    )
    # Generation mode: "fast" (MTP, fastest) | "slow" (autoregressive, most
    # robust) | "hybrid" (default, balanced — model card recommendation).
    local_detector_generation_mode: str = Field(
        default="hybrid",
        alias="LOCAL_DETECTOR_GENERATION_MODE",
    )
    # Grounding output aksar chhota hota hai; 2048 kaafi hai. Dense scenes
    # (bohat saare objects) ke liye badha sakte ho.
    local_detector_max_new_tokens: int = Field(
        default=2048,
        alias="LOCAL_DETECTOR_MAX_NEW_TOKENS",
    )
    # Model startup pe pre-load karna hai (slower boot, faster first request)
    # ya lazily first request pe (faster boot). Default: lazy.
    local_detector_warm_start: bool = Field(
        default=False,
        alias="LOCAL_DETECTOR_WARM_START",
    )

    # =====================================================
    # Hugging Face Space detector — NVIDIA LocateAnything (hosted)
    # Provider "hf_space": model NVIDIA ke apne HF Space par NVIDIA A100
    # (ZeroGPU) par chalta hai — humari machine par koi GPU/heavy deps
    # nahi chahiye, sirf `gradio_client` (core dep). Best quality + zero
    # local compute. Fair-use quota lagti hai; token optional lekin
    # recommended (higher quota + private access).
    #
    # Space endpoint (verified): api_name="/run_inference", jo detections
    # list + raw "<ref>label</ref><box>..</box>" text dono deta hai.
    # =====================================================
    hf_space_id: str = Field(
        default="nvidia/LocateAnything",
        alias="HF_SPACE_ID",
    )
    hf_space_api_name: str = Field(
        default="/run_inference",
        alias="HF_SPACE_API_NAME",
    )
    # Optional HF token — quota + private spaces ke liye. None → anonymous.
    hf_token: str | None = Field(
        default=None,
        alias="HF_TOKEN",
    )
    # Space ka model_mode arg: "fast" | "slow" | "hybrid".
    hf_space_model_mode: str = Field(
        default="hybrid",
        alias="HF_SPACE_MODEL_MODE",
    )

    # =====================================================
    # Detection defaults
    # =====================================================
    detection_threshold: float = Field(
        default=0.3,
        alias="DETECTION_THRESHOLD",
    )

    # =====================================================
    # Live streaming detection (WebSocket /api/vision/stream)
    #
    # Camera frames ka detection PULL-BASED hai: server tab hi frame maangta
    # hai jab woh free ho ("request_frame"), client turant current frame
    # bhejta hai. Isliye koi queue nahi banti — chahe provider 5s le ya 15s,
    # boxes kabhi stale-queue se nahi aate aur memory nahi barhti.
    #
    # Yeh settings us loop ke guardrails hain (ZeroGPU quota + CPU safety).
    # =====================================================
    # Ek waqt mein kitni concurrent live sessions allowed hain. HF Space ki
    # fair-use quota shared hai, isliye default deliberately chhota hai.
    stream_max_sessions: int = Field(default=2, alias="STREAM_MAX_SESSIONS")
    # Do detections ke beech minimum gap — server-side floor. Client chahe
    # kitni bhi tezi se frames de, hum provider ko is se tez hit nahi karte.
    stream_min_interval_ms: int = Field(
        default=500, alias="STREAM_MIN_INTERVAL_MS"
    )
    # Agar client itni der frame na bheje (tab background mein chala gaya,
    # network mar gaya) to session close — warna slot block rehta hai.
    stream_idle_timeout_s: float = Field(
        default=60.0, alias="STREAM_IDLE_TIMEOUT_S"
    )
    # Browser WebSocket custom headers set nahi kar sakta, isliye X-API-Key
    # ka raasta band hai. Frontend ka server-side route ek short-lived HMAC
    # ticket mint karta hai (VISION_API_KEY se signed) — yeh uska TTL hai.
    stream_ticket_ttl_s: int = Field(default=60, alias="STREAM_TICKET_TTL_S")
    # Live frames ke liye alag (chhota) dimension cap — full-res webcam frame
    # bhejne ka koi faida nahi, sirf upload + inference slow hota hai.
    stream_max_frame_dimension: int = Field(
        default=1280, alias="STREAM_MAX_FRAME_DIMENSION"
    )

    # =====================================================
    # Image input limits (safety caps — DoS/OOM se bachne ke liye)
    # =====================================================
    max_image_size_mb: float = Field(default=10.0, alias="MAX_IMAGE_SIZE_MB")
    max_image_dimension: int = Field(default=4096, alias="MAX_IMAGE_DIMENSION")
    allowed_image_types: list[str] = Field(
        default=["image/jpeg", "image/png", "image/webp", "image/gif"],
        alias="ALLOWED_IMAGE_TYPES",
    )

    # =====================================================
    # CORS
    # =====================================================
    cors_origins: list[str] = Field(
        default=[
            "http://localhost:3001",
            "http://localhost:3000",
            "http://localhost:5173",
        ],
        alias="CORS_ORIGINS",
    )
    cors_allow_methods: list[str] = Field(
        default=["GET", "POST", "OPTIONS"],
        alias="CORS_ALLOW_METHODS",
    )
    cors_allow_headers: list[str] = Field(
        default=["*"],
        alias="CORS_ALLOW_HEADERS",
    )
    cors_allow_credentials: bool = Field(
        default=True,
        alias="CORS_ALLOW_CREDENTIALS",
    )

    # =====================================================
    # Logging
    # =====================================================
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # =====================================================
    # Observability (optional — shared platform_observability)
    # Same Langfuse project as the main API; distinct service name.
    # =====================================================
    otel_service_name: str = Field(
        default="vision-service",
        alias="OTEL_SERVICE_NAME",
    )
    sentry_dsn: str | None = Field(default=None, alias="SENTRY_DSN")
    sentry_send_default_pii: bool = Field(
        default=False, alias="SENTRY_SEND_DEFAULT_PII"
    )
    langfuse_public_key: str | None = Field(
        default=None, alias="LANGFUSE_PUBLIC_KEY"
    )
    langfuse_secret_key: str | None = Field(
        default=None, alias="LANGFUSE_SECRET_KEY"
    )
    langfuse_host: str = Field(
        default="http://localhost:3000", alias="LANGFUSE_HOST"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """
    Returns a cached Settings instance.
    """
    return Settings()


settings = get_settings()
