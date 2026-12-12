from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration loaded from environment variables.
    """

    # =====================================================
    # Application
    # =====================================================
    app_name: str = Field(..., alias="APP_NAME")
    app_env: str = Field(..., alias="APP_ENV")
    debug: bool = Field(..., alias="DEBUG")

    # =====================================================
    # OpenTelemetry / Observability Service Name
    # (Fix for Langfuse service.name showing "unknown_service")
    # =====================================================
    otel_service_name: str = Field(
        default="rag-docs-api",
        alias="OTEL_SERVICE_NAME",
    )

    # =====================================================
    # Server
    # =====================================================
    host: str = Field(..., alias="HOST")
    port: int = Field(..., alias="PORT")

    # =====================================================
    # Database
    # =====================================================
    database_url: str = Field(..., alias="DATABASE_URL")
    redis_url: str = Field(..., alias="REDIS_URL")

    # =====================================================
    # Authentication
    # =====================================================
    secret_key: str = Field(..., alias="SECRET_KEY")
    algorithm: str = Field(..., alias="ALGORITHM")
    access_token_expire_minutes: int = Field(..., alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    # =====================================================
    # OpenAI
    # =====================================================
    # Optional: AetherOS runs fully offline (heuristic agents + local
    # hashing embeddings) when this is empty.
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")

    # =====================================================
    # LLM
    # =====================================================
    llm_provider: str = Field(default="openai", alias="LLM_PROVIDER")
    llm_model: str = Field(default="gpt-4.1-mini", alias="LLM_MODEL")

    # =====================================================
    # Vision Service (standalone microservice — see /vision-service)
    # In-app VisionClient inhe use karta hai. Abhi RAG isko call nahi karta
    # (interface ready hai future image-ingestion / image-chat ke liye).
    # =====================================================
    vision_service_url: str = Field(
        default="http://localhost:8001",
        alias="VISION_SERVICE_URL",
    )
    vision_api_key: str | None = Field(
        default=None,
        alias="VISION_API_KEY",
    )

    # =====================================================
    # Embeddings
    # =====================================================
    embedding_model: str = Field(..., alias="EMBEDDING_MODEL")

    # =====================================================
    # RAG
    # =====================================================
    chunk_size: int = Field(..., alias="CHUNK_SIZE")
    chunk_overlap: int = Field(..., alias="CHUNK_OVERLAP")
    top_k: int = Field(..., alias="TOP_K")
    use_hf_reranker: bool = Field(default=False, alias="USE_HF_RERANKER")

    # =====================================================
    # Crawl4AI
    # =====================================================
    max_crawl_depth: int = Field(..., alias="MAX_CRAWL_DEPTH")
    max_pages_safety_cap: int = Field(..., alias="MAX_PAGES_SAFETY_CAP")
    max_concurrent_requests: int = Field(..., alias="MAX_CONCURRENT_REQUESTS")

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
        default=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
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
    # PostgreSQL Full Text Search (FTS)
    # =====================================================
    postgres_fts_config: str = Field(
        default="english",
        alias="POSTGRES_FTS_CONFIG",
    )

    # =====================================================
    # Rate Limiting
    # =====================================================
    rate_limit_per_minute: int = Field(
        default=60,
        alias="RATE_LIMIT_PER_MINUTE",
    )

    rate_limit_skip_paths: list[str] = Field(
        default=[
            "/health",
            "/docs",
            "/redoc",
            "/openapi.json",
        ],
        alias="RATE_LIMIT_SKIP_PATHS",
    )

    # =====================================================
    # Logging
    # =====================================================
    log_level: str = Field(
        ..., alias="LOG_LEVEL"
    )  # =====================================================
    # Observability
    # =====================================================
    sentry_dsn: str | None = Field(None, alias="SENTRY_DSN")
    sentry_send_default_pii: bool = Field(False, alias="SENTRY_SEND_DEFAULT_PII")
    langfuse_public_key: str | None = Field(None, alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str | None = Field(None, alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field("http://localhost:3000", alias="LANGFUSE_HOST")

    # =====================================================
    # AetherOS — Agent Runtime
    # =====================================================
    # "heuristic" = deterministic, offline, zero-cost reasoning (default).
    # "llm" = route agent reasoning through app/llm (needs a provider key).
    agent_engine: str = Field(default="heuristic", alias="AGENT_ENGINE")
    # "inline" = workflow runs inside the API request (no Redis needed).
    # "queue"  = workflow runs are enqueued to the ARQ worker.
    workflow_execution_mode: str = Field(
        default="inline", alias="WORKFLOW_EXECUTION_MODE"
    )
    agent_timeout_seconds: float = Field(default=30.0, alias="AGENT_TIMEOUT_SECONDS")
    context_token_budget: int = Field(default=2000, alias="CONTEXT_TOKEN_BUDGET")

    # =====================================================
    # AetherOS — Governance
    # =====================================================
    approval_ttl_hours: int = Field(default=24, alias="APPROVAL_TTL_HOURS")
    approval_signing_key: str | None = Field(None, alias="APPROVAL_SIGNING_KEY")
    memory_encryption_key: str | None = Field(None, alias="MEMORY_ENCRYPTION_KEY")
    refresh_token_expire_days: int = Field(default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    login_rate_limit_per_minute: int = Field(
        default=10, alias="LOGIN_RATE_LIMIT_PER_MINUTE"
    )

    # =====================================================
    # AetherOS — Protocols (MCP / A2A)
    # =====================================================
    mcp_protocol_version: str = Field(
        default="2025-06-18", alias="MCP_PROTOCOL_VERSION"
    )
    public_base_url: str = Field(
        default="http://localhost:8000", alias="PUBLIC_BASE_URL"
    )
    a2a_timeout_seconds: float = Field(default=10.0, alias="A2A_TIMEOUT_SECONDS")
    a2a_allow_insecure_http: bool = Field(
        default=True, alias="A2A_ALLOW_INSECURE_HTTP"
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
