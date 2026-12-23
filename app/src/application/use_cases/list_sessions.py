"""Use case for listing all imported study sessions."""

from application.ports import SessionRepository
from domain import StudySession


class ListSessionsUseCase:
    """Return all available study sessions ordered by the repository."""

    def __init__(self, *, session_repository: SessionRepository) -> None:
        """Store the session repository dependency."""
        self._sessions = session_repository

    def execute(self) -> tuple[StudySession, ...]:
        """List all persisted study sessions."""
        return tuple(self._sessions.list_all())
