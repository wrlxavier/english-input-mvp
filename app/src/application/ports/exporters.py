"""Export ports for Anki cards and portable session archives."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from application.ports.repositories import StoredAudio
from domain import AnkiCandidate, RecallNote, SessionId, StudySession


@runtime_checkable
class AnkiExporter(Protocol):
    """Serializes session cloze candidates for direct Anki import."""

    def export_tsv(
        self,
        candidates: Sequence[AnkiCandidate],
        *,
        session_id: SessionId,
    ) -> bytes:
        """Serialize Anki candidates as UTF-8 tab-separated bytes."""

    def export_csv(
        self,
        candidates: Sequence[AnkiCandidate],
        *,
        session_id: SessionId,
    ) -> bytes:
        """Serialize Anki candidates as UTF-8 comma-separated bytes."""


@runtime_checkable
class SessionZipExporter(Protocol):
    """Bundles a study session and optional artifacts into a ZIP archive."""

    def export_session(
        self,
        session: StudySession,
        *,
        recall_note: RecallNote | None = None,
        audio: StoredAudio | None = None,
    ) -> bytes:
        """Return a portable ZIP archive containing the session files."""
