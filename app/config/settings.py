"""Environment-driven application settings."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "agentic-app-server"
    debug: bool = False
    api_prefix: str = "/api/v1"

    api_key: str | None = Field(default=None, description="If set, require X-API-Key on REST")
    cors_origins: str = Field(default="*", description="Comma-separated origins or *")

    redis_url: str = Field(default="redis://localhost:6379/0")
    session_ttl_seconds: int = Field(default=86400)
    cache_ttl_seconds: int = Field(default=3600)
    cache_key_prefix: str = Field(default="agentic")

    # In-process LangGraph execution settings
    langgraph_dummy_prefix: str = Field(default="[dummy-langgraph]")

    guardrails_base_url: str = Field(default="http://localhost:8081")
    guardrails_check_path: str = Field(default="/check")
    guardrails_timeout_seconds: float = Field(default=30.0)

    http_max_retries: int = 3
    http_retry_backoff_base: float = 0.5

    circuit_failure_threshold: int = 5
    circuit_recovery_seconds: float = 30.0

    guardrails_fail_open: bool = Field(
        default=False,
        description="If true, allow traffic when guardrails circuit is open or HTTP errors",
    )

    rate_limit_per_minute: int = 120
    metrics_path: str = "/metrics"


@lru_cache
def get_settings() -> Settings:
    return Settings()
