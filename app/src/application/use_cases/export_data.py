"""Use case for exporting progress logs, Anki decks, and session bundles."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from application.ports import (
    AnkiExporter,
    AudioStorage,
    ProgressLogRepository,
    SessionRepository,
    SessionZipExporter,
)
from domain import AnkiCandidate, SessionId, SessionNotFoundError


class ExportFormat(StrEnum):
    """Supported export artifact formats."""

    PROGRESS_CSV = "progress_csv"
    ANKI_TSV = "anki_tsv"
    ANKI_CSV = "anki_csv"
    SESSION_ZIP = "session_zip"


@dataclass(frozen=True, slots=True)
class ExportResult:
    """Exported payload ready for streaming or file download."""

    filename: str
    media_type: str
    content: bytes


class ExportDataUseCase:
    """Generate downloadable progress CSV, Anki TSV/CSV, or session ZIP bytes."""

    def __init__(
        self,
        *,
        session_repository: SessionRepository,
        progress_repository: ProgressLogRepository,
        audio_storage: AudioStorage,
        anki_exporter: AnkiExporter,
        zip_exporter: SessionZipExporter,
    ) -> None:
        """Store repository and exporter dependencies."""
        self._sessions = session_repository
        self._progress = progress_repository
        self._audio_storage = audio_storage
        self._anki_exporter = anki_exporter
        self._zip_exporter = zip_exporter

    def execute(
        self,
        export_format: ExportFormat,
        *,
        session_id: SessionId | None = None,
        candidates: Sequence[AnkiCandidate] | None = None,
    ) -> ExportResult:
        """Dispatch an export request based on the requested format."""
        if export_format is ExportFormat.PROGRESS_CSV:
            return self.export_progress_csv()

        if export_format is ExportFormat.ANKI_TSV:
            if session_id is not None:
                return self.export_session_anki_tsv(session_id)
            return self.export_anki_tsv(candidates or ())
        if export_format is ExportFormat.ANKI_CSV:
            if session_id is not None:
                return self.export_session_anki_csv(session_id)
            return self.export_anki_csv(candidates or ())

        if session_id is None:
            raise ValueError(
                f"session_id is required for export format '{export_format.value}'."
            )
        return self.export_session_zip(session_id)

    def export_progress_csv(self) -> ExportResult:
        """Export the cumulative progress log as UTF-8 CSV bytes."""
        return ExportResult(
            filename="progress.csv",
            media_type="text/csv; charset=utf-8",
            content=self._progress.read_csv_bytes(),
        )

    def export_anki_tsv(self, candidates: Sequence[AnkiCandidate]) -> ExportResult:
        """Export standalone Anki cards as UTF-8 Basic HTML TSV bytes."""
        return ExportResult(
            filename="anki.tsv",
            media_type="text/tab-separated-values; charset=utf-8",
            content=self._anki_exporter.export_tsv(candidates),
        )

    def export_session_anki_tsv(self, session_id: SessionId) -> ExportResult:
        """Export a session's Anki cards as UTF-8 Basic HTML TSV bytes."""
        session = self._sessions.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundError(session_id.value)

        return ExportResult(
            filename=f"{session.session_id}-anki.tsv",
            media_type="text/tab-separated-values; charset=utf-8",
            content=self._anki_exporter.export_tsv(session.anki_candidates),
        )

    def export_anki_csv(self, candidates: Sequence[AnkiCandidate]) -> ExportResult:
        """Export standalone Anki cards as UTF-8 CSV bytes."""
        return ExportResult(
            filename="anki.csv",
            media_type="text/csv; charset=utf-8",
            content=self._anki_exporter.export_csv(candidates),
        )

    def export_session_anki_csv(self, session_id: SessionId) -> ExportResult:
        """Export a session's Anki cards as UTF-8 CSV bytes."""
        session = self._sessions.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundError(session_id.value)

        return ExportResult(
            filename=f"{session.session_id}-anki.csv",
            media_type="text/csv; charset=utf-8",
            content=self._anki_exporter.export_csv(session.anki_candidates),
        )

    def export_session_zip(self, session_id: SessionId) -> ExportResult:
        """Export a session and its optional recall note and audio as a ZIP."""
        session = self._sessions.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundError(session_id.value)

        recall_note = self._sessions.get_recall_note(session.session_id)
        audio = self._audio_storage.get(session.session_id)
        return ExportResult(
            filename=f"{session.session_id}.zip",
            media_type="application/zip",
            content=self._zip_exporter.export_session(
                session,
                recall_note=recall_note,
                audio=audio,
            ),
        )
