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
    # Local open-vocabulary detector (optional, heavy deps)
    # Installed via the `local` extra: `uv sync --extra local`.
    # Agar torch/transformers available na ho to loader gracefully
    # None return karta hai (reranker.py jaisa fallback pattern).
    # =====================================================
    local_detector_model: str = Field(
        default="IDEA-Research/grounding-dino-tiny",
        alias="LOCAL_DETECTOR_MODEL",
    )
    # "auto" → cuda agar available, warna mps (Apple), warna cpu
    local_detector_device: str = Field(
        default="auto",
        alias="LOCAL_DETECTOR_DEVICE",
    )
    # Model startup pe pre-load karna hai (slower boot, faster first request)
    # ya lazily first request pe (faster boot). Default: lazy.
    local_detector_warm_start: bool = Field(
        default=False,
        alias="LOCAL_DETECTOR_WARM_START",
    )

    # =====================================================
    # Detection defaults
    # =====================================================
    detection_threshold: float = Field(
        default=0.3,
        alias="DETECTION_THRESHOLD",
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
        default=["http://localhost:3000", "http://localhost:5173"],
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
    # Observability (optional — same Sentry pattern as main app)
    # =====================================================
    sentry_dsn: str | None = Field(default=None, alias="SENTRY_DSN")
    sentry_send_default_pii: bool = Field(
        default=False, alias="SENTRY_SEND_DEFAULT_PII"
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
