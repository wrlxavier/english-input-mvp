"""Internal validation helpers shared across domain entities."""

from domain.errors import InvalidStudyMaterialError


def require_non_empty_text(value: str, field_name: str) -> str:
    """Strip surrounding whitespace and reject empty strings."""
    normalized = value.strip()
    if not normalized:
        raise InvalidStudyMaterialError(f"{field_name} must not be empty.")
    return normalized


def normalize_optional_text(value: str | None) -> str | None:
    """Strip surrounding whitespace and map blank strings to None."""
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None
