"""Filesystem-backed session repository using JSON and Markdown files."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from domain import (
    AnkiCandidate,
    DialogueTurn,
    RecallNote,
    SessionId,
    StudySession,
)
from infrastructure.storage._paths import (
    SESSIONS_DIR_NAME,
    atomic_write_text,
    resolve_session_dir,
)

CONTENT_FILENAME = "content.json"
NOTES_FILENAME = "notes.md"


def serialize_session(session: StudySession) -> dict[str, Any]:
    """Convert a ``StudySession`` aggregate into a JSON-serializable dict."""
    return {
        "session_id": session.session_id.value,
        "topic": session.topic,
        "target_level": session.target_level,
        "noticing_focus": session.noticing_focus,
        "turns": [
            {
                "order": turn.order,
                "speaker": turn.speaker,
                "tone_emotion": turn.tone_emotion,
                "pace": turn.pace,
                "text": turn.text,
                "slash_reading": turn.slash_reading,
                "cloze_text": turn.cloze_text,
                "voice_profile": turn.voice_profile,
                "start_sec": turn.start_sec,
                "end_sec": turn.end_sec,
            }
            for turn in session.turns
        ],
        "speaking_prompt": session.speaking_prompt,
        "writing_prompt": session.writing_prompt,
        "wcf_focus": session.wcf_focus,
        "anki_candidates": [
            {
                "cloze_sentence": candidate.cloze_sentence,
                "target_chunk": candidate.target_chunk,
                "contextual_meaning": candidate.contextual_meaning,
                "audio_turn_order": candidate.audio_turn_order,
            }
            for candidate in session.anki_candidates
        ],
        "has_audio": session.has_audio,
        "created_at": session.created_at.isoformat(),
    }


def deserialize_session(payload: dict[str, Any]) -> StudySession:
    """Reconstruct a ``StudySession`` aggregate from parsed JSON data."""
    turns = tuple(
        DialogueTurn(
            order=item["order"],
            speaker=item["speaker"],
            tone_emotion=item["tone_emotion"],
            pace=item["pace"],
            text=item["text"],
            slash_reading=item["slash_reading"],
            cloze_text=item["cloze_text"],
            voice_profile=item.get("voice_profile"),
            start_sec=item.get("start_sec"),
            end_sec=item.get("end_sec"),
        )
        for item in payload["turns"]
    )
    anki_candidates = tuple(
        AnkiCandidate(
            cloze_sentence=item["cloze_sentence"],
            target_chunk=item["target_chunk"],
            contextual_meaning=item["contextual_meaning"],
            audio_turn_order=item.get("audio_turn_order"),
        )
        for item in payload.get("anki_candidates", ())
    )
    created_at_raw = payload.get("created_at")
    created_at = (
        datetime.fromisoformat(created_at_raw)
        if isinstance(created_at_raw, str)
        else datetime.now(UTC)
    )
    return StudySession(
        session_id=SessionId.from_string(payload["session_id"]),
        topic=payload["topic"],
        target_level=payload["target_level"],
        noticing_focus=payload["noticing_focus"],
        turns=turns,
        speaking_prompt=payload["speaking_prompt"],
        writing_prompt=payload["writing_prompt"],
        wcf_focus=payload["wcf_focus"],
        anki_candidates=anki_candidates,
        has_audio=bool(payload.get("has_audio", False)),
        created_at=created_at,
    )


class FileSystemSessionRepository:
    """Store each study session under ``sessions/<session_id>/``."""

    def __init__(self, study_data_dir: Path) -> None:
        """Initialize the repository rooted at ``study_data_dir``."""
        self._study_data_dir = study_data_dir

    def exists(self, session_id: SessionId) -> bool:
        """Return whether ``content.json`` exists for ``session_id``."""
        content_path = (
            resolve_session_dir(self._study_data_dir, session_id) / CONTENT_FILENAME
        )
        return content_path.is_file()

    def save(self, session: StudySession) -> None:
        """Atomically persist the session as ``content.json``."""
        session_dir = resolve_session_dir(self._study_data_dir, session.session_id)
        serialized = json.dumps(
            serialize_session(session),
            ensure_ascii=False,
            indent=2,
        )
        atomic_write_text(session_dir / CONTENT_FILENAME, f"{serialized}\n")

    def get_by_id(self, session_id: SessionId) -> StudySession | None:
        """Load a session from ``content.json``, or return None if missing."""
        content_path = (
            resolve_session_dir(self._study_data_dir, session_id) / CONTENT_FILENAME
        )
        if not content_path.is_file():
            return None
        payload: dict[str, Any] = json.loads(content_path.read_text(encoding="utf-8"))
        return deserialize_session(payload)

    def list_all(self) -> Sequence[StudySession]:
        """Return all valid sessions sorted by session identifier."""
        sessions_root = self._study_data_dir / SESSIONS_DIR_NAME
        if not sessions_root.is_dir():
            return ()

        sessions: list[StudySession] = []
        for entry in sorted(sessions_root.iterdir(), key=lambda path: path.name):
            content_path = entry / CONTENT_FILENAME
            if not entry.is_dir() or not content_path.is_file():
                continue
            payload: dict[str, Any] = json.loads(
                content_path.read_text(encoding="utf-8")
            )
            sessions.append(deserialize_session(payload))
        return tuple(sessions)

    def save_recall_note(self, note: RecallNote) -> None:
        """Atomically persist closed-book recall markdown to ``notes.md``."""
        session_dir = resolve_session_dir(self._study_data_dir, note.session_id)
        atomic_write_text(session_dir / NOTES_FILENAME, note.content)

    def get_recall_note(self, session_id: SessionId) -> RecallNote | None:
        """Load ``notes.md`` for ``session_id``, or return None if absent."""
        notes_path = (
            resolve_session_dir(self._study_data_dir, session_id) / NOTES_FILENAME
        )
        if not notes_path.is_file():
            return None
        updated_at = datetime.fromtimestamp(notes_path.stat().st_mtime, tz=UTC)
        return RecallNote(
            session_id=session_id,
            content=notes_path.read_text(encoding="utf-8"),
            updated_at=updated_at,
        )
