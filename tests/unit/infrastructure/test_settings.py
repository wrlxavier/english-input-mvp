from pathlib import Path

import pytest

from infrastructure.config.settings import Settings, get_settings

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


def test_settings_defaults_are_safe_for_local_first_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in ("APP_ENV", "LOG_LEVEL", "STUDY_DATA_DIR", "ELEVENLABS_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.app_env == "development"
    assert settings.is_development is True
    assert settings.log_level == "INFO"
    assert settings.study_data_dir == Path("./study_data")
    assert settings.elevenlabs_api_key is None
    assert settings.secret_values() == ()


def test_settings_reads_environment_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("STUDY_DATA_DIR", "/tmp/custom-study-data")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-test-secret-12345")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.app_env == "production"
    assert settings.is_development is False
    assert settings.log_level == "DEBUG"
    assert settings.study_data_dir == Path("/tmp/custom-study-data")
    assert settings.elevenlabs_api_key is not None
    assert settings.elevenlabs_api_key.get_secret_value() == "el-test-secret-12345"
    assert settings.secret_values() == ("el-test-secret-12345",)
    assert "el-test-secret-12345" not in repr(settings)
    assert "el-test-secret-12345" not in str(settings)


def test_settings_treats_blank_elevenlabs_key_as_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", "   ")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.elevenlabs_api_key is None
    assert settings.secret_values() == ()


def test_settings_loads_from_env_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in ("APP_ENV", "LOG_LEVEL", "STUDY_DATA_DIR", "ELEVENLABS_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "APP_ENV=staging",
                "LOG_LEVEL=WARNING",
                f"STUDY_DATA_DIR={tmp_path / 'data'}",
                "ELEVENLABS_API_KEY=",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)  # type: ignore[call-arg]

    assert settings.app_env == "staging"
    assert settings.log_level == "WARNING"
    assert settings.study_data_dir == tmp_path / "data"
    assert settings.elevenlabs_api_key is None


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
