"""Exporters for Anki cloze decks (TSV/CSV) and portable session ZIP bundles."""

import csv
import io
import json
import zipfile
from collections.abc import Sequence
from typing import Final

from application.ports import StoredAudio
from domain import AnkiCandidate, RecallNote, SessionId, StudySession
from infrastructure.storage.session_repository import (
    CONTENT_FILENAME,
    NOTES_FILENAME,
    serialize_session,
)

ANKI_CSV_COLUMNS: Final[tuple[str, ...]] = (
    "cloze_sentence",
    "target_chunk",
    "contextual_meaning",
    "tags",
)


def _candidate_tags(candidate: AnkiCandidate, session_id: SessionId) -> str:
    tags = [f"session:{session_id.value}"]
    if candidate.audio_turn_order is not None:
        tags.append(f"turn:{candidate.audio_turn_order}")
    return " ".join(tags)


def _sanitize_tsv_cell(value: str) -> str:
    return value.replace("\t", " ")


class AnkiTsvExporter:
    """Serialize session ``AnkiCandidate`` items into Anki-ready TSV or CSV."""

    def export_tsv(
        self,
        candidates: Sequence[AnkiCandidate],
        *,
        session_id: SessionId,
    ) -> bytes:
        """Export candidates as headerless UTF-8 tab-separated bytes."""
        buffer = io.StringIO()
        writer = csv.writer(
            buffer,
            delimiter="\t",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        for candidate in candidates:
            writer.writerow(
                (
                    _sanitize_tsv_cell(candidate.cloze_sentence),
                    _sanitize_tsv_cell(candidate.target_chunk),
                    _sanitize_tsv_cell(candidate.contextual_meaning),
                    _candidate_tags(candidate, session_id),
                )
            )
        return buffer.getvalue().encode("utf-8")

    def export_csv(
        self,
        candidates: Sequence[AnkiCandidate],
        *,
        session_id: SessionId,
    ) -> bytes:
        """Export candidates as UTF-8 CSV bytes with a descriptive header row."""
        buffer = io.StringIO()
        writer = csv.writer(
            buffer,
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        writer.writerow(ANKI_CSV_COLUMNS)
        for candidate in candidates:
            writer.writerow(
                (
                    candidate.cloze_sentence,
                    candidate.target_chunk,
                    candidate.contextual_meaning,
                    _candidate_tags(candidate, session_id),
                )
            )
        return buffer.getvalue().encode("utf-8")


class ZipSessionExporter:
    """Package a study session and optional artifacts into a ZIP archive."""

    def export_session(
        self,
        session: StudySession,
        *,
        recall_note: RecallNote | None = None,
        audio: StoredAudio | None = None,
    ) -> bytes:
        """Create an in-memory ZIP containing ``content.json`` and optional files."""
        prefix = session.session_id.value
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            content_json = json.dumps(
                serialize_session(session),
                ensure_ascii=False,
                indent=2,
            )
            zf.writestr(f"{prefix}/{CONTENT_FILENAME}", f"{content_json}\n")
            if recall_note is not None:
                zf.writestr(f"{prefix}/{NOTES_FILENAME}", recall_note.content)
            if audio is not None:
                zf.writestr(f"{prefix}/{audio.filename}", audio.content)
        return buffer.getvalue()
