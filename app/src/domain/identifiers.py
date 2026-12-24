"""Typed identifier value objects for the domain layer."""

import re
import uuid
from dataclasses import dataclass
from typing import Final, Self

from domain.errors import InvalidSessionIdError

_SESSION_ID_MAX_LENGTH: Final[int] = 64
_SESSION_ID_PATTERN: Final[re.Pattern[str]] = re.compile(
    rf"^[A-Za-z0-9][A-Za-z0-9_-]{{0,{_SESSION_ID_MAX_LENGTH - 1}}}$"
)


@dataclass(frozen=True, slots=True)
class SessionId:
    """Validated, filesystem-safe identifier for a study session.

    Accepts alphanumeric slugs and date-based keys such as ``2026-W52-D01`` or
    ``coffee-shop-01``. Rejects dots, slashes, backslashes, whitespace, null
    bytes, and leading hyphens/underscores to prevent path traversal.
    """

    value: str

    def __post_init__(self) -> None:
        """Validate the session identifier format and safety invariants."""
        if not self.value:
            raise InvalidSessionIdError(self.value, reason="must not be empty")
        if len(self.value) > _SESSION_ID_MAX_LENGTH:
            raise InvalidSessionIdError(
                self.value,
                reason=f"must be at most {_SESSION_ID_MAX_LENGTH} characters",
            )
        if not _SESSION_ID_PATTERN.fullmatch(self.value):
            raise InvalidSessionIdError(
                self.value,
                reason=(
                    "must start with an alphanumeric character and contain only "
                    "ASCII letters, digits, hyphens, or underscores"
                ),
            )

    @classmethod
    def from_string(cls, raw: str) -> Self:
        """Construct a validated ``SessionId`` from a raw string."""
        return cls(value=raw)

    @classmethod
    def generate(cls) -> Self:
        """Generate a new unique, random, filesystem-safe UUIDv4 session ID."""
        return cls(value=str(uuid.uuid4()))

    def __str__(self) -> str:
        """Return the raw string representation of the identifier."""
        return self.value
