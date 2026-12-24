from pathlib import Path

import pytest

from infrastructure.config.settings import (
    DEFAULT_ELEVENLABS_MODEL_ID,
    DEFAULT_ELEVENLABS_OUTPUT_FORMAT,
    DEFAULT_ELEVENLABS_PAUSE_SEC,
    Settings,
    get_settings,
)

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_EXAMPLE_PATH = REPO_ROOT / ".env.example"


def _parse_env_keys(env_path: Path) -> set[str]:
    keys: set[str] = set()
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, _ = line.partition("=")
        assert sep == "=", f"Invalid env entry in {env_path}: {raw_line!r}"
        keys.add(key.strip())
    return keys


def _settings_env_keys() -> set[str]:
    keys: set[str] = set()
    for field_name, field_info in Settings.model_fields.items():
        alias = field_info.alias
        keys.add(alias if isinstance(alias, str) else field_name)
    return keys


def test_settings_defaults_allow_stateless_boot_without_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in _settings_env_keys():
        monkeypatch.delenv(key, raising=False)

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.app_env == "development"
    assert settings.is_development is True
    assert settings.log_level == "INFO"
    assert settings.elevenlabs_api_key is None
    assert settings.is_audio_configured is False
    assert settings.elevenlabs_voice_slot_a is None
    assert settings.elevenlabs_voice_slot_b is None
    assert settings.elevenlabs_voice_slot_c is None
    assert settings.elevenlabs_voice_slot_d is None
    assert settings.elevenlabs_default_voice_id is None
    assert settings.elevenlabs_model_id == DEFAULT_ELEVENLABS_MODEL_ID
    assert DEFAULT_ELEVENLABS_MODEL_ID == "eleven_v4"
    assert settings.elevenlabs_output_format == DEFAULT_ELEVENLABS_OUTPUT_FORMAT
    assert settings.elevenlabs_pause_sec == DEFAULT_ELEVENLABS_PAUSE_SEC
    assert settings.elevenlabs_voice_map() == {}
    assert settings.elevenlabs_voice_settings() == {}
    assert settings.secret_values() == ()


def test_settings_reads_elevenlabs_overrides_and_hides_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-test-secret-12345")
    monkeypatch.setenv("ELEVENLABS_VOICE_SLOT_A", "voice-a")
    monkeypatch.setenv("ELEVENLABS_VOICE_SLOT_B", "voice-b")
    monkeypatch.setenv("ELEVENLABS_VOICE_SLOT_C", "voice-c")
    monkeypatch.setenv("ELEVENLABS_VOICE_SLOT_D", "voice-d")
    monkeypatch.setenv("ELEVENLABS_DEFAULT_VOICE_ID", "voice-default")
    monkeypatch.setenv("ELEVENLABS_MODEL_ID", "eleven_turbo_v2_5")
    monkeypatch.setenv("ELEVENLABS_OUTPUT_FORMAT", "mp3_22050_32")
    monkeypatch.setenv("ELEVENLABS_PAUSE_SEC", "0.6")
    monkeypatch.setenv("ELEVENLABS_STABILITY", "0.45")
    monkeypatch.setenv("ELEVENLABS_SIMILARITY_BOOST", "0.8")
    monkeypatch.setenv("ELEVENLABS_STYLE", "0.1")
    monkeypatch.setenv("ELEVENLABS_SPEED", "0.95")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.app_env == "production"
    assert settings.is_development is False
    assert settings.log_level == "DEBUG"
    assert settings.is_audio_configured is True
    assert settings.elevenlabs_api_key is not None
    assert settings.elevenlabs_api_key.get_secret_value() == "el-test-secret-12345"
    assert settings.secret_values() == ("el-test-secret-12345",)
    assert "el-test-secret-12345" not in repr(settings)
    assert "el-test-secret-12345" not in str(settings)
    assert settings.elevenlabs_voice_map() == {
        "voice_slot_a": "voice-a",
        "voice_slot_b": "voice-b",
        "voice_slot_c": "voice-c",
        "voice_slot_d": "voice-d",
    }
    assert settings.elevenlabs_default_voice_id == "voice-default"
    assert settings.elevenlabs_model_id == "eleven_turbo_v2_5"
    assert settings.elevenlabs_output_format == "mp3_22050_32"
    assert settings.elevenlabs_pause_sec == 0.6
    assert settings.elevenlabs_voice_settings() == {
        "stability": 0.45,
        "similarity_boost": 0.8,
        "style": 0.1,
        "speed": 0.95,
    }


def test_settings_treats_blank_optional_values_as_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", "   ")
    monkeypatch.setenv("ELEVENLABS_VOICE_SLOT_A", "   ")
    monkeypatch.setenv("ELEVENLABS_STABILITY", "   ")
    monkeypatch.setenv("ELEVENLABS_MODEL_ID", "   ")
    monkeypatch.setenv("ELEVENLABS_OUTPUT_FORMAT", "   ")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.elevenlabs_api_key is None
    assert settings.is_audio_configured is False
    assert settings.elevenlabs_voice_slot_a is None
    assert settings.elevenlabs_stability is None
    assert settings.elevenlabs_model_id == DEFAULT_ELEVENLABS_MODEL_ID
    assert settings.elevenlabs_output_format == DEFAULT_ELEVENLABS_OUTPUT_FORMAT
    assert settings.secret_values() == ()


def test_settings_loads_from_env_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in _settings_env_keys():
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "APP_ENV=staging",
                "LOG_LEVEL=WARNING",
                "ELEVENLABS_API_KEY=",
                "ELEVENLABS_VOICE_SLOT_A=slot-a-id",
                "ELEVENLABS_PAUSE_SEC=0.35",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)  # type: ignore[call-arg]

    assert settings.app_env == "staging"
    assert settings.log_level == "WARNING"
    assert settings.elevenlabs_api_key is None
    assert settings.elevenlabs_voice_slot_a == "slot-a-id"
    assert settings.elevenlabs_pause_sec == 0.35


def test_env_example_has_exact_key_parity_with_settings() -> None:
    assert ENV_EXAMPLE_PATH.is_file(), "Expected .env.example to exist at repo root"
    assert _parse_env_keys(ENV_EXAMPLE_PATH) == _settings_env_keys()


def test_get_settings_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    get_settings.cache_clear()
    try:
        monkeypatch.setenv("LOG_LEVEL", "ERROR")
        first = get_settings()
        second = get_settings()
        assert first is second
        assert first.log_level == "ERROR"
    finally:
        get_settings.cache_clear()
