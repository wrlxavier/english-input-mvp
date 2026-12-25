import json
import logging
from collections.abc import Iterator
from typing import cast

import pytest

from infrastructure.config.settings import Settings, get_settings
from infrastructure.logging import (
    REDACTED,
    bind_correlation_id,
    configure_logging,
    reset_correlation_id,
)

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def reset_logging_state() -> Iterator[None]:
    root_logger = logging.getLogger()
    previous_handlers = list(root_logger.handlers)
    previous_level = root_logger.level
    uvicorn_states = {
        name: (
            list(logging.getLogger(name).handlers),
            logging.getLogger(name).level,
            logging.getLogger(name).propagate,
        )
        for name in ("uvicorn", "uvicorn.error", "uvicorn.access")
    }
    get_settings.cache_clear()

    yield

    root_logger.handlers[:] = previous_handlers
    root_logger.setLevel(previous_level)
    for name, (handlers, level, propagate) in uvicorn_states.items():
        runtime_logger = logging.getLogger(name)
        runtime_logger.handlers[:] = handlers
        runtime_logger.setLevel(level)
        runtime_logger.propagate = propagate
    get_settings.cache_clear()


def _load_json_logs(output: str) -> list[dict[str, object]]:
    parsed_logs: list[dict[str, object]] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        assert isinstance(payload, dict)
        parsed_logs.append(cast(dict[str, object], payload))
    return parsed_logs


def test_configure_logging_emits_structured_json_with_correlation_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(APP_ENV="development", LOG_LEVEL="INFO", _env_file=None)  # type: ignore[call-arg]
    configure_logging(settings)

    logger = logging.getLogger("tests.structured")
    token = bind_correlation_id("req-abc-123")
    try:
        logger.info(
            "Request completed",
            extra={
                "path": "/health",
                "method": "GET",
                "status_code": 200,
                "duration_ms": 4.2,
            },
        )
    finally:
        reset_correlation_id(token)

    logs = _load_json_logs(capsys.readouterr().out)
    assert len(logs) == 1
    entry = logs[0]

    assert isinstance(entry.get("timestamp"), str)
    assert entry.get("level") == "INFO"
    assert entry.get("logger") == "tests.structured"
    assert entry.get("message") == "Request completed"
    assert entry.get("correlation_id") == "req-abc-123"
    assert entry.get("request_id") == "req-abc-123"
    assert entry.get("path") == "/health"
    assert entry.get("method") == "GET"
    assert entry.get("status_code") == 200
    assert entry.get("duration_ms") == 4.2


def test_secret_values_are_never_logged_in_messages_extras_or_tracebacks(
    capsys: pytest.CaptureFixture[str],
) -> None:
    secret = "sk_live_super_secret_elevenlabs_key_98765"
    settings = Settings(
        APP_ENV="development",
        LOG_LEVEL="DEBUG",
        ELEVENLABS_API_KEY=secret,
        _env_file=None,  # type: ignore[call-arg]
    )
    configure_logging(settings)
    logger = logging.getLogger("tests.secrets")

    logger.info("Loaded settings object: %s", settings)
    logger.info("Direct secret leaked: %s", secret)
    logger.warning(
        "Header leak",
        extra={
            "api_key": secret,
            "elevenlabs_api_key": secret,
            "path": f"/api/v1/materials/generate?api_key={secret}",
        },
    )
    try:
        raise RuntimeError(f"Upstream call failed with key {secret}")
    except RuntimeError:
        logger.exception("Audio synthesis failed")

    raw_output = capsys.readouterr().out
    assert secret not in raw_output

    logs = _load_json_logs(raw_output)
    assert len(logs) == 4
    assert REDACTED in cast(str, logs[1]["message"])
    assert "api_key" not in logs[2]
    assert "elevenlabs_api_key" not in logs[2]
    assert REDACTED in cast(str, logs[2]["path"])
    assert REDACTED in cast(str, logs[3]["stack_trace"])


def test_sensitive_key_value_patterns_are_redacted_even_without_known_secrets(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(APP_ENV="production", LOG_LEVEL="INFO", _env_file=None)  # type: ignore[call-arg]
    configure_logging(settings)
    logger = logging.getLogger("tests.patterns")

    logger.info('{"elevenlabs_api_key": "inline-key-111", "topic": "travel"}')
    logger.info("Authorization: Bearer jwt-token-222")
    logger.info("xi-api-key: header-key-333")
    logger.info("Callback url https://example.test?api_key=query-key-444&ok=1")

    raw_output = capsys.readouterr().out
    for leaked_value in (
        "inline-key-111",
        "jwt-token-222",
        "header-key-333",
        "query-key-444",
    ):
        assert leaked_value not in raw_output

    logs = _load_json_logs(raw_output)
    assert len(logs) == 4
    assert "travel" in cast(str, logs[0]["message"])
    assert "ok=1" in cast(str, logs[3]["message"])


def test_tracebacks_are_omitted_outside_development(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(APP_ENV="production", LOG_LEVEL="INFO", _env_file=None)  # type: ignore[call-arg]
    configure_logging(settings)
    logger = logging.getLogger("tests.prod")

    try:
        raise ValueError("unexpected failure")
    except ValueError:
        logger.exception("Unhandled error")

    logs = _load_json_logs(capsys.readouterr().out)
    assert len(logs) == 1
    assert "stack_trace" not in logs[0]


def test_invalid_log_level_falls_back_to_info(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(APP_ENV="production", LOG_LEVEL="NOT_A_LEVEL", _env_file=None)  # type: ignore[call-arg]
    configure_logging(settings)
    logger = logging.getLogger("tests.level")

    logger.debug("should be filtered out")
    logger.info("should be emitted")

    logs = _load_json_logs(capsys.readouterr().out)
    assert len(logs) == 1
    assert logs[0]["message"] == "should be emitted"
