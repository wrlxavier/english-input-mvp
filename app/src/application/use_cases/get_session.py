"""Use case for retrieving a single study session by identifier."""

from application.ports import SessionRepository
from domain import SessionId, SessionNotFoundError, StudySession


class GetSessionUseCase:
    """Load an existing study session or raise ``SessionNotFoundError``."""

    def __init__(self, *, session_repository: SessionRepository) -> None:
        """Store the session repository dependency."""
        self._sessions = session_repository

    def execute(self, session_id: SessionId) -> StudySession:
        """Return the requested study session."""
        session = self._sessions.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundError(session_id.value)
        return session
