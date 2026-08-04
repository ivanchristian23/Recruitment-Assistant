from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Atlas Recruit API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:3000"]

    database_url: str = "postgresql+psycopg://atlas:atlas@localhost:5432/atlas"
    redis_url: str = "redis://localhost:6379/0"
    object_storage_endpoint: str = "http://localhost:9000"
    object_storage_access_key: str = "atlas"
    object_storage_secret_key: str = "atlas-secret"
    object_storage_bucket: str = "atlas-recruit-cvs"
    object_storage_region: str = "us-east-1"
    object_storage_server_side_encryption: str = ""
    max_cv_size_mb: int = 10
    max_batch_files: int = 200
    max_batch_total_mb: int = 250
    clamd_host: str | None = None
    clamd_port: int = 3310
    require_malware_scan: bool = False
    run_tasks_eagerly: bool = True
    seed_demo_data: bool = True

    google_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash-lite"
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
