"""Domain layer: pure entities, value objects, invariants, and domain errors.

This layer must remain framework-independent and rely only on the Python
standard library. It must not import FastAPI, Starlette, Pydantic, HTTP clients,
or outer architecture layers.
"""

from domain.errors import (
    DomainError,
    DuplicateSessionError,
    InvalidAudioExtensionError,
    InvalidSessionIdError,
    InvalidShadowingScoreError,
    SessionNotFoundError,
)
from domain.identifiers import SessionId
from domain.progress import ProgressEntry
from domain.session import AnkiCandidate, DialogueTurn, RecallNote, StudySession

__all__ = [
    "AnkiCandidate",
    "DialogueTurn",
    "DomainError",
    "DuplicateSessionError",
    "InvalidAudioExtensionError",
    "InvalidSessionIdError",
    "InvalidShadowingScoreError",
    "ProgressEntry",
    "RecallNote",
    "SessionId",
    "SessionNotFoundError",
    "StudySession",
]
