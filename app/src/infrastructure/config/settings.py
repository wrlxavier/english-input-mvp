"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEVELOPMENT_ENVS: frozenset[str] = frozenset({"dev", "development", "local"})


class Settings(BaseSettings):
    """Runtime settings with safe defaults for local-first execution."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        populate_by_name=True,
    )

    app_env: str = Field(alias="APP_ENV", default="development")
    log_level: str = Field(alias="LOG_LEVEL", default="INFO")
    study_data_dir: Path = Field(
        alias="STUDY_DATA_DIR",
        default=Path("./study_data"),
    )
    elevenlabs_api_key: SecretStr | None = Field(
        alias="ELEVENLABS_API_KEY",
        default=None,
    )

    @field_validator("elevenlabs_api_key", mode="before")
    @classmethod
    def _normalize_optional_secret(cls, value: object) -> object:
        """Treat blank or whitespace-only secret values as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def is_development(self) -> bool:
        """Return whether the current runtime should emit dev diagnostics."""
        return self.app_env.strip().lower() in _DEVELOPMENT_ENVS

    def secret_values(self) -> tuple[str, ...]:
        """Return configured non-empty secret values for log redaction."""
        if self.elevenlabs_api_key is None:
            return ()
        secret = self.elevenlabs_api_key.get_secret_value()
        return (secret,) if secret else ()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
