"""Application configuration via Pydantic BaseSettings."""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection settings."""

    POSTGRES_DB: str = Field(default="nyayaeval")
    POSTGRES_USER: str = Field(default="nyayaeval")
    POSTGRES_PASSWORD: str = Field(default="changeme_pg_secret")
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://nyayaeval:changeme_pg_secret@postgres:5432/nyayaeval"
    )
    DB_POOL_SIZE: int = Field(default=10)
    DB_MAX_OVERFLOW: int = Field(default=20)
    DB_POOL_TIMEOUT: int = Field(default=30)

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


class RedisSettings(BaseSettings):
    """Redis connection settings."""

    REDIS_URL: str = Field(default="redis://:changeme_redis_secret@redis:6379/0")
    REDIS_PASSWORD: str = Field(default="changeme_redis_secret")
    CELERY_BROKER_URL: str = Field(
        default="redis://:changeme_redis_secret@redis:6379/1"
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://:changeme_redis_secret@redis:6379/2"
    )

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


class MinIOSettings(BaseSettings):
    """MinIO object storage settings."""

    MINIO_ENDPOINT: str = Field(default="minio:9000")
    MINIO_ACCESS_KEY: str = Field(default="nyayaeval_minio")
    MINIO_SECRET_KEY: str = Field(default="changeme_minio_secret")
    MINIO_BUCKET_DOCS: str = Field(default="nyayaeval-docs")
    MINIO_BUCKET_REPORTS: str = Field(default="nyayaeval-reports")
    MINIO_BUCKET_TEXT: str = Field(default="nyayaeval-text")
    MINIO_USE_SSL: bool = Field(default=False)

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


class LLMSettings(BaseSettings):
    """Local LLM inference settings."""

    LLM_MODEL_PATH: str = Field(
        default="/models/mistral-7b-instruct-v0.2.Q4_K_M.gguf"
    )
    LLM_N_CTX: int = Field(default=4096)
    LLM_N_THREADS: int = Field(default=4)
    LLM_N_GPU_LAYERS: int = Field(default=0)
    LLM_MAX_TOKENS: int = Field(default=2048)
    LLM_TEMPERATURE: float = Field(default=0.1)
    LLM_FALLBACK_PROVIDER: str = Field(default="mistral")
    LLM_FALLBACK_API_URL: str = Field(default="https://api.mistral.ai/v1/chat/completions")
    LLM_FALLBACK_MODEL: str = Field(default="mistral-small-latest")
    LLM_FALLBACK_API_KEY: str = Field(default="")

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


class SecuritySettings(BaseSettings):
    """JWT and encryption settings."""
    AES_ENCRYPTION_KEY: str = Field(default="changeme_aes_key_must_be_32_bytes!")

    @field_validator("AES_ENCRYPTION_KEY")
    @classmethod
    def validate_aes_key_length(cls, v: str) -> str:
        """AES-256 requires exactly 32 bytes (warning-only in dev)."""
        import os

        if len(v.encode("utf-8")) != 32:
            if os.getenv("ENVIRONMENT", "development") == "production":
                raise ValueError("AES_ENCRYPTION_KEY must be exactly 32 bytes")
        return v

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


class ClamAVSettings(BaseSettings):
    """ClamAV antivirus scanner settings."""

    CLAMAV_HOST: str = Field(default="clamav")
    CLAMAV_PORT: int = Field(default=3310)
    CLAMAV_TIMEOUT: int = Field(default=60)

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


class Settings(BaseSettings):
    """Root settings composing all sub-settings."""

    APP_NAME: str = Field(default="NyayaEval Sovereign")
    APP_VERSION: str = Field(default="1.0.0")
    LOG_LEVEL: str = Field(default="INFO")
    ENVIRONMENT: str = Field(default="production")
    CORS_ORIGINS: str = Field(default="http://localhost:3000,http://localhost:80")
    CELERY_TASK_ALWAYS_EAGER: bool = Field(default=False)
    LOCAL_STORAGE_DIR: str = Field(default="./local_storage")

    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    minio: MinIOSettings = Field(default_factory=MinIOSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    clamav: ClamAVSettings = Field(default_factory=ClamAVSettings)

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    model_config = {"env_file": ".env", "env_prefix": "", "extra": "ignore", "env_file_encoding": "utf-8"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton settings instance."""
    return Settings()
