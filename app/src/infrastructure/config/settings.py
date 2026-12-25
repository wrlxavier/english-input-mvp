"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEVELOPMENT_ENVS: frozenset[str] = frozenset({"dev", "development", "local"})
# Default to eleven_v4 for expressive inline Audio Tags and high voice fidelity.
DEFAULT_ELEVENLABS_MODEL_ID = "eleven_v4"
DEFAULT_ELEVENLABS_OUTPUT_FORMAT = "mp3_44100_128"
DEFAULT_ELEVENLABS_PAUSE_SEC = 0.45


class Settings(BaseSettings):
    """Runtime settings with safe defaults for stateless execution."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        populate_by_name=True,
    )

    app_env: str = Field(alias="APP_ENV", default="development")
    log_level: str = Field(alias="LOG_LEVEL", default="INFO")

    elevenlabs_api_key: SecretStr | None = Field(
        alias="ELEVENLABS_API_KEY",
        default=None,
    )
    elevenlabs_voice_slot_a: str | None = Field(
        alias="ELEVENLABS_VOICE_SLOT_A",
        default=None,
    )
    elevenlabs_voice_slot_b: str | None = Field(
        alias="ELEVENLABS_VOICE_SLOT_B",
        default=None,
    )
    elevenlabs_voice_slot_c: str | None = Field(
        alias="ELEVENLABS_VOICE_SLOT_C",
        default=None,
    )
    elevenlabs_voice_slot_d: str | None = Field(
        alias="ELEVENLABS_VOICE_SLOT_D",
        default=None,
    )
    elevenlabs_default_voice_id: str | None = Field(
        alias="ELEVENLABS_DEFAULT_VOICE_ID",
        default=None,
    )
    elevenlabs_model_id: str = Field(
        alias="ELEVENLABS_MODEL_ID",
        default=DEFAULT_ELEVENLABS_MODEL_ID,
    )
    elevenlabs_output_format: str = Field(
        alias="ELEVENLABS_OUTPUT_FORMAT",
        default=DEFAULT_ELEVENLABS_OUTPUT_FORMAT,
    )
    elevenlabs_pause_sec: float = Field(
        alias="ELEVENLABS_PAUSE_SEC",
        default=DEFAULT_ELEVENLABS_PAUSE_SEC,
        ge=0.0,
    )
    elevenlabs_stability: float | None = Field(
        alias="ELEVENLABS_STABILITY",
        default=None,
        ge=0.0,
        le=1.0,
    )
    elevenlabs_similarity_boost: float | None = Field(
        alias="ELEVENLABS_SIMILARITY_BOOST",
        default=None,
        ge=0.0,
        le=1.0,
    )
    elevenlabs_style: float | None = Field(
        alias="ELEVENLABS_STYLE",
        default=None,
        ge=0.0,
        le=1.0,
    )
    elevenlabs_speed: float | None = Field(
        alias="ELEVENLABS_SPEED",
        default=None,
        gt=0.0,
    )

    @field_validator(
        "elevenlabs_api_key",
        "elevenlabs_voice_slot_a",
        "elevenlabs_voice_slot_b",
        "elevenlabs_voice_slot_c",
        "elevenlabs_voice_slot_d",
        "elevenlabs_default_voice_id",
        "elevenlabs_stability",
        "elevenlabs_similarity_boost",
        "elevenlabs_style",
        "elevenlabs_speed",
        mode="before",
    )
    @classmethod
    def _normalize_optional_value(cls, value: object) -> object:
        """Treat blank or whitespace-only optional env values as unset."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    @field_validator("elevenlabs_model_id", mode="before")
    @classmethod
    def _normalize_model_id(cls, value: object) -> object:
        """Fallback to default model ID when blank."""
        if isinstance(value, str):
            return value.strip() or DEFAULT_ELEVENLABS_MODEL_ID
        return value

    @field_validator("elevenlabs_output_format", mode="before")
    @classmethod
    def _normalize_output_format(cls, value: object) -> object:
        """Fallback to default output format when blank."""
        if isinstance(value, str):
            return value.strip() or DEFAULT_ELEVENLABS_OUTPUT_FORMAT
        return value

    @property
    def is_development(self) -> bool:
        """Return whether the current runtime should emit dev diagnostics."""
        return self.app_env.strip().lower() in _DEVELOPMENT_ENVS

    @property
    def is_audio_configured(self) -> bool:
        """Return whether an ElevenLabs API key is currently set."""
        return bool(self.secret_values())

    def secret_values(self) -> tuple[str, ...]:
        """Return configured non-empty secret values for log redaction."""
        if self.elevenlabs_api_key is None:
            return ()
        secret = self.elevenlabs_api_key.get_secret_value().strip()
        return (secret,) if secret else ()

    def elevenlabs_voice_map(self) -> dict[str, str]:
        """Return normalized voice slot mappings configured in settings."""
        slots = (
            ("voice_slot_a", self.elevenlabs_voice_slot_a),
            ("voice_slot_b", self.elevenlabs_voice_slot_b),
            ("voice_slot_c", self.elevenlabs_voice_slot_c),
            ("voice_slot_d", self.elevenlabs_voice_slot_d),
        )
        return {key: value for key, value in slots if value}

    def elevenlabs_voice_settings(self) -> dict[str, float]:
        """Return optional ElevenLabs ``voice_settings`` payload overrides."""
        overrides: dict[str, float] = {}
        optional_fields = (
            ("stability", self.elevenlabs_stability),
            ("similarity_boost", self.elevenlabs_similarity_boost),
            ("style", self.elevenlabs_style),
            ("speed", self.elevenlabs_speed),
        )
        for key, value in optional_fields:
            if value is not None:
                overrides[key] = value
        return overrides


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
