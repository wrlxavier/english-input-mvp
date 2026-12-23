"""Use case for saving closed-book free recall markdown notes."""

from dataclasses import dataclass

from application.ports import Clock, SessionRepository
from domain import RecallNote, SessionId, SessionNotFoundError


@dataclass(frozen=True, slots=True)
class SaveRecallNoteCommand:
    """Input payload for persisting a session's free recall markdown."""

    session_id: SessionId
    content: str


class SaveRecallNoteUseCase:
    """Persist closed-book free recall notes for an existing session."""

    def __init__(
        self,
        *,
        session_repository: SessionRepository,
        clock: Clock,
    ) -> None:
        """Store the session repository and clock dependencies."""
        self._sessions = session_repository
        self._clock = clock

    def execute(self, command: SaveRecallNoteCommand) -> RecallNote:
        """Validate session existence and save the recall markdown note."""
        if not self._sessions.exists(command.session_id):
            raise SessionNotFoundError(command.session_id.value)

        note = RecallNote(
            session_id=command.session_id,
            content=command.content,
            updated_at=self._clock.now(),
        )
        self._sessions.save_recall_note(note)
        return note
