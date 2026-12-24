"""Exporters for Anki Basic HTML decks (TSV/CSV) and session ZIP bundles."""

import csv
import io
import json
import re
import zipfile
from collections.abc import Sequence
from typing import Final

from application.ports import StoredAudio
from domain import AnkiCandidate, RecallNote, StudySession
from infrastructure.storage.session_repository import (
    CONTENT_FILENAME,
    NOTES_FILENAME,
    serialize_session,
)

ANKI_TSV_DIRECTIVES: Final[tuple[str, ...]] = (
    "#separator:tab",
    "#html:true",
    "#notetype:Basic",
)

ANKI_CSV_COLUMNS: Final[tuple[str, ...]] = (
    "front_sentence",
    "target_chunk",
    "pronunciation_ipa",
    "synonyms",
    "usage_explanation",
)

_UNSAFE_TSV_WHITESPACE_RE = re.compile(r"[\t\r\n]+")


def _sanitize_tsv_cell(value: str) -> str:
    """Replace stray tabs and line breaks so a TSV row stays on one line."""
    return _UNSAFE_TSV_WHITESPACE_RE.sub(" ", value).strip()


def format_anki_front(candidate: AnkiCandidate) -> str:
    """Return the sanitized HTML Front field for Anki's Basic note type."""
    return _sanitize_tsv_cell(candidate.front_sentence)


def format_anki_back(candidate: AnkiCandidate) -> str:
    """Return the sanitized HTML Back field for Anki's Basic note type."""
    pronunciation = _sanitize_tsv_cell(candidate.pronunciation_ipa)
    synonyms = _sanitize_tsv_cell(candidate.synonyms)
    explanation = _sanitize_tsv_cell(candidate.usage_explanation)
    if synonyms:
        return (
            f"{pronunciation}<br><br><i>Synonyms:</i> {synonyms}<br><br>{explanation}"
        )
    return f"{pronunciation}<br><br>{explanation}"


class AnkiTsvExporter:
    """Serialize ``AnkiCandidate`` items into Anki-ready Basic HTML TSV or CSV."""

    def export_tsv(self, candidates: Sequence[AnkiCandidate]) -> bytes:
        """Export candidates as UTF-8 Basic HTML TSV with Anki import directives."""
        buffer = io.StringIO()
        for directive in ANKI_TSV_DIRECTIVES:
            buffer.write(f"{directive}\n")

        writer = csv.writer(
            buffer,
            delimiter="\t",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        for candidate in candidates:
            writer.writerow(
                (
                    format_anki_front(candidate),
                    format_anki_back(candidate),
                )
            )
        return buffer.getvalue().encode("utf-8")

    def export_csv(self, candidates: Sequence[AnkiCandidate]) -> bytes:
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
                    _sanitize_tsv_cell(candidate.front_sentence),
                    _sanitize_tsv_cell(candidate.target_chunk),
                    _sanitize_tsv_cell(candidate.pronunciation_ipa),
                    _sanitize_tsv_cell(candidate.synonyms),
                    _sanitize_tsv_cell(candidate.usage_explanation),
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
