"""Helpers for parsing pasted JSON payloads in the presentation layer."""

import json
import re
from typing import Any

_CODE_FENCE_PATTERN = re.compile(
    r"^```[A-Za-z0-9_-]*[ \t]*\r?\n(.*?)\r?\n?[ \t]*```$",
    re.DOTALL,
)


def strip_markdown_code_fence(raw_text: str) -> str:
    """Strip surrounding whitespace and an outer Markdown code fence if present."""
    cleaned = raw_text.strip()
    match = _CODE_FENCE_PATTERN.fullmatch(cleaned)
    if match is not None:
        return match.group(1).strip()
    return cleaned


def parse_json_object(raw_text: str) -> dict[str, Any]:
    """Strip optional Markdown fences and parse a JSON object payload.

    Args:
        raw_text: Raw JSON string, optionally wrapped in triple-backtick fences.

    Returns:
        dict[str, Any]: Parsed top-level JSON object.

    Raises:
        ValueError: If the payload is blank, malformed JSON, or not a JSON object.
    """
    cleaned = strip_markdown_code_fence(raw_text)
    if not cleaned:
        raise ValueError("JSON payload must not be empty.")

    try:
        parsed: Any = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Malformed JSON payload at line {error.lineno}, "
            f"column {error.colno}: {error.msg}."
        ) from error

    if not isinstance(parsed, dict):
        raise ValueError("JSON payload must be a top-level object.")

    return parsed


def parse_json_array(raw_text: str) -> list[Any]:
    """Strip optional Markdown fences and parse a JSON array payload.

    Args:
        raw_text: Raw JSON string, optionally wrapped in triple-backtick fences.

    Returns:
        list[Any]: Parsed top-level JSON array.

    Raises:
        ValueError: If the payload is blank, malformed JSON, or not a JSON array.
    """
    cleaned = strip_markdown_code_fence(raw_text)
    if not cleaned:
        raise ValueError("JSON payload must not be empty.")

    try:
        parsed: Any = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Malformed JSON payload at line {error.lineno}, "
            f"column {error.colno}: {error.msg}."
        ) from error

    if not isinstance(parsed, list):
        raise ValueError("JSON payload must be a top-level array.")

    return parsed
