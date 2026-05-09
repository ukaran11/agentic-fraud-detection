from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # === Application ===
    app_name: str = "Agentic Fraud Investigation System"
    api_version: str = "v1"
    environment: str = "development"
    log_level: str = "INFO"
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # === Gemini LLM ===
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash-001"

    # === Database ===
    database_url: str = (
        "postgresql+asyncpg://fraud_user:fraud_pass@localhost:5432/frauddb"
    )

    # === Redis ===
    redis_url: str = "redis://localhost:6379"

    # === ChromaDB ===
    chromadb_path: str = "./chromadb_data"

    # === ML Model ===
    ml_model_path: str = "./ml/models/fraud_model.joblib"

    # === Fraud Thresholds ===
    fraud_score_threshold: float = 0.5
    auto_block_threshold: float = 0.9

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: object) -> List[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v  # type: ignore[return-value]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def database_url_sync(self) -> str:
        """Sync version for Alembic migrations."""
        return self.database_url.replace("+asyncpg", "+psycopg2")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
