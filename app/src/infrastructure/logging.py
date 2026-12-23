"""Structured JSON logging configuration with secret redaction."""

from __future__ import annotations

import json
import logging
import re
import sys
from collections.abc import Iterable
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from infrastructure.config.settings import Settings, get_settings

CORRELATION_ID_HEADER = "X-Correlation-ID"
REDACTED = "[REDACTED]"

_ALLOWED_EXTRA_ATTRIBUTES: tuple[str, ...] = (
    "path",
    "method",
    "status_code",
    "duration_ms",
    "error_code",
)

_SENSITIVE_KEY_PARTS: frozenset[str] = frozenset(
    {
        "api_key",
        "apikey",
        "authorization",
        "cookie",
        "credential",
        "password",
        "private_key",
        "secret",
        "token",
    }
)

_SENSITIVE_ASSIGNMENT_PATTERN = re.compile(
    r"(?i)(?P<prefix>\b(?:"
    r"elevenlabs_api_key|xi-api-key|x-api-key|api[_-]?key|authorization|"
    r"access[_-]?token|refresh[_-]?token|password|secret|token"
    r")[\"'`]?\s*[:=]\s*[\"'`]?(?:Bearer\s+)?)"
    r"(?P<value>[^\s,;\"'&}]+)"
)

_correlation_id_context: ContextVar[str | None] = ContextVar(
    "correlation_id",
    default=None,
)


def generate_correlation_id() -> str:
    """Generate a correlation identifier for per-request tracing."""
    return str(uuid4())


def resolve_correlation_id(correlation_id: str | None) -> str:
    """Reuse the client-provided correlation ID when present."""
    if correlation_id is None:
        return generate_correlation_id()

    normalized_correlation_id = correlation_id.strip()
    if normalized_correlation_id:
        return normalized_correlation_id
    return generate_correlation_id()


def bind_correlation_id(correlation_id: str) -> Token[str | None]:
    """Bind the current correlation identifier to the execution context."""
    return _correlation_id_context.set(correlation_id)


def reset_correlation_id(token: Token[str | None]) -> None:
    """Reset the correlation identifier for the current execution context."""
    _correlation_id_context.reset(token)


def get_correlation_id() -> str | None:
    """Return the correlation identifier bound to the current execution context."""
    return _correlation_id_context.get()


def _normalize_secret_values(secret_values: Iterable[str]) -> tuple[str, ...]:
    """Deduplicate and sort secret values longest-first for safe replacement."""
    unique_secrets = {value for value in secret_values if value}
    return tuple(sorted(unique_secrets, key=len, reverse=True))


def _is_sensitive_key(key: str) -> bool:
    """Return whether a log attribute key likely holds a secret value."""
    normalized = key.strip().lower().replace("-", "_")
    return any(part in normalized for part in _SENSITIVE_KEY_PARTS)


def _redact_text(text: str, secret_values: tuple[str, ...]) -> str:
    """Replace known secrets and sensitive key/value assignments in text."""
    redacted = text
    for secret in secret_values:
        if secret in redacted:
            redacted = redacted.replace(secret, REDACTED)

    def _mask_assignment(match: re.Match[str]) -> str:
        return f"{match.group('prefix')}{REDACTED}"

    return _SENSITIVE_ASSIGNMENT_PATTERN.sub(_mask_assignment, redacted)


def _redact_value(value: Any, secret_values: tuple[str, ...]) -> Any:
    """Recursively redact sensitive keys and secret substrings in log values."""
    if isinstance(value, str):
        return _redact_text(value, secret_values)
    if isinstance(value, dict):
        return {
            key: (
                REDACTED
                if isinstance(key, str) and _is_sensitive_key(key)
                else _redact_value(item, secret_values)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_value(item, secret_values) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact_value(item, secret_values) for item in value)
    return value


class JsonFormatter(logging.Formatter):
    """Serialize log records to single-line JSON payloads with secret redaction."""

    def __init__(
        self,
        *,
        include_traceback: bool,
        secret_values: Iterable[str] = (),
    ) -> None:
        """Configure traceback inclusion and literal secret values to redact."""
        super().__init__()
        self._include_traceback = include_traceback
        self._secret_values = _normalize_secret_values(secret_values)

    def format(self, record: logging.LogRecord) -> str:
        """Render the log record as a redacted JSON string."""
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": _redact_text(record.getMessage(), self._secret_values),
        }

        correlation_id = get_correlation_id()
        if correlation_id is not None:
            redacted_correlation_id = _redact_text(
                correlation_id,
                self._secret_values,
            )
            payload["correlation_id"] = redacted_correlation_id
            payload["request_id"] = redacted_correlation_id

        for attribute in _ALLOWED_EXTRA_ATTRIBUTES:
            value = getattr(record, attribute, None)
            if value is not None:
                payload[attribute] = _redact_value(value, self._secret_values)

        if self._include_traceback and isinstance(record.exc_info, tuple):
            payload["stack_trace"] = _redact_text(
                self.formatException(record.exc_info),
                self._secret_values,
            )

        return json.dumps(payload, default=str)


def configure_logging(settings: Settings | None = None) -> None:
    """Configure application loggers to emit structured JSON logs to stdout."""
    resolved_settings = settings if settings is not None else get_settings()
    log_level = _resolve_log_level(resolved_settings.log_level)
    formatter = JsonFormatter(
        include_traceback=resolved_settings.is_development,
        secret_values=resolved_settings.secret_values(),
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(log_level)
    root_logger.addHandler(handler)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        runtime_logger = logging.getLogger(logger_name)
        runtime_logger.handlers.clear()
        runtime_logger.setLevel(log_level)
        runtime_logger.propagate = False
        runtime_logger.addHandler(handler)


def _resolve_log_level(log_level: str) -> int:
    """Resolve a textual log level to the stdlib logging constant."""
    resolved_level = logging.getLevelName(log_level.strip().upper())
    if isinstance(resolved_level, int):
        return resolved_level
    return logging.INFO
