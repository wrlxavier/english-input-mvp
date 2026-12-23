"""Use case for validating and appending a study progress entry."""

import datetime as dt
from dataclasses import dataclass

from application.ports import Clock, ProgressLogRepository, SessionRepository
from domain import ProgressEntry, SessionId, SessionNotFoundError


@dataclass(frozen=True, slots=True)
class LogProgressCommand:
    """Input payload for recording an end-of-session progress row."""

    session_id: SessionId
    shadowing_pct: int | float
    entry_date: dt.date | None = None
    topic: str | None = None
    structures_seen: str = ""
    listening_gaps: str = ""
    speaking_errors: str = ""
    writing_errors: str = ""
    wcf_focus: str | None = None
    notes: str = ""


class LogProgressUseCase:
    """Validate and append a progress entry linked to an existing session."""

    def __init__(
        self,
        *,
        session_repository: SessionRepository,
        progress_repository: ProgressLogRepository,
        clock: Clock,
    ) -> None:
        """Store repository and clock dependencies."""
        self._sessions = session_repository
        self._progress = progress_repository
        self._clock = clock

    def execute(self, command: LogProgressCommand) -> ProgressEntry:
        """Validate the session and append a new ``ProgressEntry``."""
        session = self._sessions.get_by_id(command.session_id)
        if session is None:
            raise SessionNotFoundError(command.session_id.value)

        entry = ProgressEntry(
            date=(
                command.entry_date
                if command.entry_date is not None
                else self._clock.now().date()
            ),
            session_id=session.session_id,
            topic=command.topic if command.topic is not None else session.topic,
            structures_seen=command.structures_seen,
            listening_gaps=command.listening_gaps,
            speaking_errors=command.speaking_errors,
            writing_errors=command.writing_errors,
            wcf_focus=(
                command.wcf_focus
                if command.wcf_focus is not None
                else session.wcf_focus
            ),
            shadowing_pct=command.shadowing_pct,
            notes=command.notes,
        )
        self._progress.append(entry)
        return entry
