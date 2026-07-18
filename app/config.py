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
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")

    # =====================================================
    # LLM
    # =====================================================
    llm_provider: str = Field(..., alias="LLM_PROVIDER")
    llm_model: str = Field(..., alias="LLM_MODEL")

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

    # =====================================================
    # Crawl4AI
    # =====================================================
    max_crawl_depth: int = Field(..., alias="MAX_CRAWL_DEPTH")
    max_pages_safety_cap: int = Field(..., alias="MAX_PAGES_SAFETY_CAP")
    max_concurrent_requests: int = Field(..., alias="MAX_CONCURRENT_REQUESTS")

    # =====================================================
    # Logging
    # =====================================================
    log_level: str = Field(..., alias="LOG_LEVEL")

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
