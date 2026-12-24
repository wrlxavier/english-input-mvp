"""Use case for importing a new study session with optional audio."""

from dataclasses import dataclass

from application.ports import AudioStorage, Clock, SessionRepository
from domain import (
    AnkiCandidate,
    DialogueTurn,
    DuplicateSessionError,
    SessionId,
    StudySession,
)


@dataclass(frozen=True, slots=True)
class AudioUpload:
    """Optional audio payload submitted alongside an imported session."""

    filename: str
    content: bytes


@dataclass(frozen=True, slots=True)
class ImportSessionCommand:
    """Input data required to import a new active-study session."""

    topic: str
    target_level: str
    noticing_focus: str
    turns: tuple[DialogueTurn, ...]
    speaking_prompt: str
    writing_prompt: str
    wcf_focus: str
    anki_candidates: tuple[AnkiCandidate, ...] = ()
    session_id: SessionId | None = None
    audio: AudioUpload | None = None


class ImportSessionUseCase:
    """Validate uniqueness and persist a newly imported study session."""

    def __init__(
        self,
        *,
        session_repository: SessionRepository,
        audio_storage: AudioStorage,
        clock: Clock,
    ) -> None:
        """Store repository, audio storage, and clock dependencies."""
        self._sessions = session_repository
        self._audio_storage = audio_storage
        self._clock = clock

    def execute(self, command: ImportSessionCommand) -> StudySession:
        """Import and persist a session plus optional audio bytes."""
        if command.session_id is not None:
            if self._sessions.exists(command.session_id):
                raise DuplicateSessionError(command.session_id.value)
            session_id = command.session_id
        else:
            session_id = SessionId.generate()
            while self._sessions.exists(session_id):
                session_id = SessionId.generate()

        session = StudySession(
            session_id=session_id,
            topic=command.topic,
            target_level=command.target_level,
            noticing_focus=command.noticing_focus,
            turns=command.turns,
            speaking_prompt=command.speaking_prompt,
            writing_prompt=command.writing_prompt,
            wcf_focus=command.wcf_focus,
            anki_candidates=command.anki_candidates,
            has_audio=command.audio is not None,
            created_at=self._clock.now(),
        )

        audio_saved = False
        if command.audio is not None:
            self._audio_storage.save(
                session.session_id,
                filename=command.audio.filename,
                content=command.audio.content,
            )
            audio_saved = True

        try:
            self._sessions.save(session)
        except Exception:
            if audio_saved:
                self._audio_storage.delete(session.session_id)
            raise

        return session
