from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/wanderai"
    jwt_secret_key: str = Field(default="change-this-secret-before-production", min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    ml_service_url: str = "http://localhost:9000/recommendations"
    # local = built-in engine, service = external ML_SERVICE_URL, mock = two fixed samples
    recommendation_engine: Literal["local", "service", "mock"] = "local"
    catalog_db_path: str | None = None
    ml_timeout_seconds: float = 8.0

    @computed_field
    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
