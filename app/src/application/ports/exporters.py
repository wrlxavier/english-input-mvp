"""Export ports for Anki cards and portable session archives."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from application.ports.repositories import StoredAudio
from domain import AnkiCandidate, RecallNote, StudySession


@runtime_checkable
class AnkiExporter(Protocol):
    """Serializes monolingual contextual flashcards for direct Anki import."""

    def export_tsv(self, candidates: Sequence[AnkiCandidate]) -> bytes:
        """Serialize Anki cards as UTF-8 Basic HTML tab-separated bytes."""

    def export_csv(self, candidates: Sequence[AnkiCandidate]) -> bytes:
        """Serialize Anki cards as UTF-8 comma-separated bytes."""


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
