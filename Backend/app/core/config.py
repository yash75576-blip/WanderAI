import re
import secrets

from pydantic import Field, computed_field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Values that were once published in this repository, so they protect nothing.
PUBLIC_KEYS = {"change-this-secret-before-production", "replace-with-a-long-random-secret"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./wanderai.db"
    jwt_secret_key: str = Field(default="")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    google_client_id: str = ""  # empty hides "Continue with Google"
    catalog_db_path: str | None = None
    # Folder with the built frontend. When it exists, the API serves the website too.
    frontend_dir: str = "../Frontend/dist"

    @field_validator("database_url")
    @classmethod
    def use_installed_driver(cls, value: str) -> str:
        """Hosts hand out postgres:// or postgresql:// addresses. This app uses the psycopg 3 driver."""
        return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", value.strip())

    @model_validator(mode="after")
    def check_signing_key(self) -> "Settings":
        if len(self.jwt_secret_key) >= 32 and self.jwt_secret_key not in PUBLIC_KEYS:
            return self
        if self.app_env != "development":
            raise ValueError("Set JWT_SECRET_KEY to a private random value of at least 32 characters")
        # In development a temporary key is enough. Logins end when the server restarts.
        self.jwt_secret_key = secrets.token_urlsafe(48)
        return self

    @computed_field
    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
