"""Repository and audio storage ports for application use cases."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from domain import ProgressEntry, RecallNote, SessionId, StudySession


@dataclass(frozen=True, slots=True)
class StoredAudio:
    """Binary audio payload returned by an audio storage adapter."""

    filename: str
    content: bytes


@runtime_checkable
class SessionRepository(Protocol):
    """Persistence contract for study sessions and their recall notes."""

    def exists(self, session_id: SessionId) -> bool:
        """Return whether a session with the given identifier already exists."""

    def save(self, session: StudySession) -> None:
        """Persist a study session aggregate."""

    def get_by_id(self, session_id: SessionId) -> StudySession | None:
        """Load a study session by identifier, or return None if missing."""

    def list_all(self) -> Sequence[StudySession]:
        """Return all persisted study sessions."""

    def save_recall_note(self, note: RecallNote) -> None:
        """Persist the closed-book free recall markdown note for a session."""

    def get_recall_note(self, session_id: SessionId) -> RecallNote | None:
        """Load the recall note for a session, or return None if absent."""


@runtime_checkable
class ProgressLogRepository(Protocol):
    """Persistence contract for the append-only study progress log."""

    def append(self, entry: ProgressEntry) -> None:
        """Append a validated progress entry to the log."""

    def list_all(self) -> Sequence[ProgressEntry]:
        """Return all recorded progress entries in chronological write order."""

    def read_csv_bytes(self) -> bytes:
        """Return the full progress log encoded as UTF-8 CSV bytes."""


@runtime_checkable
class AudioStorage(Protocol):
    """Persistence contract for optional per-session audio files."""

    def save(self, session_id: SessionId, *, filename: str, content: bytes) -> str:
        """Persist session audio bytes and return the stored filename."""

    def exists(self, session_id: SessionId) -> bool:
        """Return whether an audio file exists for the given session."""

    def get(self, session_id: SessionId) -> StoredAudio | None:
        """Load the stored audio file for a session, or return None if absent."""

    def delete(self, session_id: SessionId) -> None:
        """Remove stored audio for a session if it exists."""
