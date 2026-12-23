"""Shared filesystem helpers and system clock for flat-file storage."""

import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from domain import InvalidSessionIdError, SessionId

SESSIONS_DIR_NAME = "sessions"


class SystemClock:
    """Default ``Clock`` adapter returning the current UTC datetime."""

    def now(self) -> datetime:
        """Return the current timezone-aware UTC datetime."""
        return datetime.now(UTC)


def resolve_session_dir(study_data_dir: Path, session_id: SessionId) -> Path:
    """Resolve and verify a session directory stays inside ``sessions/``."""
    sessions_root = (study_data_dir / SESSIONS_DIR_NAME).resolve()
    candidate = (sessions_root / session_id.value).resolve()
    if candidate.parent != sessions_root:
        raise InvalidSessionIdError(
            session_id.value,
            reason="resolved path escapes the sessions directory",
        )
    return candidate


def atomic_write_bytes(target: Path, data: bytes) -> None:
    """Atomically write bytes to ``target`` via temp file and ``os.replace``."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def atomic_write_text(target: Path, content: str) -> None:
    """Atomically write UTF-8 text to ``target``."""
    atomic_write_bytes(target, content.encode("utf-8"))
