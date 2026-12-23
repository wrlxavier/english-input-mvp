"""CSV-backed progress log repository with atomic, crash-safe appends."""

import csv
import datetime as dt
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from domain import ProgressEntry, SessionId
from infrastructure.storage._paths import atomic_write_bytes

PROGRESS_FILENAME: Final[str] = "progress.csv"
PROGRESS_CSV_COLUMNS: Final[tuple[str, ...]] = (
    "date",
    "session_id",
    "topic",
    "structures_seen",
    "listening_gaps",
    "speaking_errors",
    "writing_errors",
    "wcf_focus",
    "shadowing_pct",
    "notes",
)


def _format_row(row: Sequence[str]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def _format_shadowing_pct(value: int | float) -> str:
    if isinstance(value, int):
        return str(value)
    if value.is_integer():
        return str(int(value))
    return str(value)


def _parse_shadowing_pct(raw: str) -> int | float:
    if "." in raw:
        parsed = float(raw)
        return int(parsed) if parsed.is_integer() else parsed
    return int(raw)


class CsvProgressRepository:
    """Manage ``study_data/progress.csv`` with automatic headers and atomic writes."""

    def __init__(self, study_data_dir: Path) -> None:
        """Initialize the CSV progress repository rooted at ``study_data_dir``."""
        self._csv_path = study_data_dir / PROGRESS_FILENAME

    def append(self, entry: ProgressEntry) -> None:
        """Atomically append a ``ProgressEntry`` row, writing the header if needed."""
        row_bytes = _format_row(
            (
                entry.date.isoformat(),
                entry.session_id.value,
                entry.topic,
                entry.structures_seen,
                entry.listening_gaps,
                entry.speaking_errors,
                entry.writing_errors,
                entry.wcf_focus,
                _format_shadowing_pct(entry.shadowing_pct),
                entry.notes,
            )
        )

        if self._csv_path.is_file():
            existing = self._csv_path.read_bytes()
        else:
            existing = b""

        if not existing:
            payload = _format_row(PROGRESS_CSV_COLUMNS) + row_bytes
        elif existing.endswith(b"\n"):
            payload = existing + row_bytes
        else:
            payload = existing + b"\n" + row_bytes

        atomic_write_bytes(self._csv_path, payload)

    def list_all(self) -> Sequence[ProgressEntry]:
        """Parse and return all recorded progress entries in file order."""
        if not self._csv_path.is_file():
            return ()

        raw_text = self._csv_path.read_text(encoding="utf-8")
        if not raw_text.strip():
            return ()

        reader = csv.DictReader(io.StringIO(raw_text))
        entries: list[ProgressEntry] = []
        for row in reader:
            entries.append(
                ProgressEntry(
                    date=dt.date.fromisoformat(row["date"]),
                    session_id=SessionId.from_string(row["session_id"]),
                    topic=row["topic"],
                    structures_seen=row.get("structures_seen", ""),
                    listening_gaps=row.get("listening_gaps", ""),
                    speaking_errors=row.get("speaking_errors", ""),
                    writing_errors=row.get("writing_errors", ""),
                    wcf_focus=row.get("wcf_focus", ""),
                    shadowing_pct=_parse_shadowing_pct(row["shadowing_pct"]),
                    notes=row.get("notes", ""),
                )
            )
        return tuple(entries)

    def read_csv_bytes(self) -> bytes:
        """Return the full ``progress.csv`` bytes, or a header-only CSV if absent."""
        if self._csv_path.is_file():
            existing = self._csv_path.read_bytes()
            if existing:
                return existing
        return _format_row(PROGRESS_CSV_COLUMNS)
