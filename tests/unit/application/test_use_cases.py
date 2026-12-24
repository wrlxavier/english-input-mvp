from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest

from application import (
    AnkiExporter,
    AudioStorage,
    AudioUpload,
    Clock,
    ExportDataUseCase,
    ExportFormat,
    GetSessionUseCase,
    ImportSessionCommand,
    ImportSessionUseCase,
    ListSessionsUseCase,
    LogProgressCommand,
    LogProgressUseCase,
    ProgressLogRepository,
    SaveRecallNoteCommand,
    SaveRecallNoteUseCase,
    SessionRepository,
    SessionZipExporter,
    StoredAudio,
)
from domain import (
    AnkiCandidate,
    DialogueTurn,
    DuplicateSessionError,
    InvalidShadowingScoreError,
    ProgressEntry,
    RecallNote,
    SessionId,
    SessionNotFoundError,
    StudySession,
)

pytestmark = pytest.mark.unit


class FakeClock:
    def __init__(self, current: datetime) -> None:
        self._current = current

    def now(self) -> datetime:
        return self._current


class InMemorySessionRepository:
    def __init__(self, *, fail_on_save: bool = False) -> None:
        self._sessions: dict[SessionId, StudySession] = {}
        self._notes: dict[SessionId, RecallNote] = {}
        self.fail_on_save = fail_on_save

    def exists(self, session_id: SessionId) -> bool:
        return session_id in self._sessions

    def save(self, session: StudySession) -> None:
        if self.fail_on_save:
            raise OSError("disk full")
        self._sessions[session.session_id] = session

    def get_by_id(self, session_id: SessionId) -> StudySession | None:
        return self._sessions.get(session_id)

    def list_all(self) -> Sequence[StudySession]:
        return list(self._sessions.values())

    def save_recall_note(self, note: RecallNote) -> None:
        self._notes[note.session_id] = note

    def get_recall_note(self, session_id: SessionId) -> RecallNote | None:
        return self._notes.get(session_id)


class InMemoryAudioStorage:
    def __init__(self) -> None:
        self._files: dict[SessionId, StoredAudio] = {}

    def save(self, session_id: SessionId, *, filename: str, content: bytes) -> str:
        ext = filename.rsplit(".", maxsplit=1)[-1].lower()
        stored_name = f"audio.{ext}"
        self._files[session_id] = StoredAudio(filename=stored_name, content=content)
        return stored_name

    def exists(self, session_id: SessionId) -> bool:
        return session_id in self._files

    def get(self, session_id: SessionId) -> StoredAudio | None:
        return self._files.get(session_id)

    def delete(self, session_id: SessionId) -> None:
        self._files.pop(session_id, None)


class InMemoryProgressRepository:
    def __init__(self) -> None:
        self.entries: list[ProgressEntry] = []

    def append(self, entry: ProgressEntry) -> None:
        self.entries.append(entry)

    def list_all(self) -> Sequence[ProgressEntry]:
        return list(self.entries)

    def read_csv_bytes(self) -> bytes:
        header = "date,session_id,topic,shadowing_pct\n"
        rows = "".join(
            f"{e.date.isoformat()},{e.session_id},{e.topic},{e.shadowing_pct}\n"
            for e in self.entries
        )
        return (header + rows).encode("utf-8")


class FakeAnkiExporter:
    def export_tsv(self, candidates: Sequence[AnkiCandidate]) -> bytes:
        lines = [
            f"{c.front_sentence}\t{c.pronunciation_ipa}<br><br>{c.usage_explanation}"
            for c in candidates
        ]
        return "\n".join(lines).encode("utf-8")

    def export_csv(self, candidates: Sequence[AnkiCandidate]) -> bytes:
        lines = [
            f'"{c.front_sentence}","{c.target_chunk}","{c.pronunciation_ipa}",'
            f'"{c.synonyms}","{c.usage_explanation}"'
            for c in candidates
        ]
        return "\n".join(lines).encode("utf-8")


class FakeZipExporter:
    def __init__(self) -> None:
        self.last_recall_note: RecallNote | None = None
        self.last_audio: StoredAudio | None = None

    def export_session(
        self,
        session: StudySession,
        *,
        recall_note: RecallNote | None = None,
        audio: StoredAudio | None = None,
    ) -> bytes:
        self.last_recall_note = recall_note
        self.last_audio = audio
        return f"ZIP:{session.session_id}".encode()


def _sample_command(
    session_id: str = "2026-W52-D01",
    *,
    audio: AudioUpload | None = None,
    anki_candidates: tuple[AnkiCandidate, ...] = (),
) -> ImportSessionCommand:
    return ImportSessionCommand(
        session_id=SessionId(session_id),
        topic="Coffee shop small talk",
        target_level="B2",
        noticing_focus="Phrasal verbs",
        turns=(
            DialogueTurn(
                order=1,
                speaker="Alex",
                tone_emotion="friendly",
                pace="natural",
                text="Let's grab a quick coffee.",
                slash_reading="Let's grab / a quick coffee.",
                cloze_text="Let's {{c1::grab}} a quick coffee.",
            ),
        ),
        speaking_prompt="Order a drink.",
        writing_prompt="Write 3 sentences.",
        wcf_focus="Articles",
        anki_candidates=anki_candidates,
        audio=audio,
    )


def test_fakes_satisfy_runtime_protocols() -> None:
    now = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)
    assert isinstance(FakeClock(now), Clock)
    assert isinstance(InMemorySessionRepository(), SessionRepository)
    assert isinstance(InMemoryAudioStorage(), AudioStorage)
    assert isinstance(InMemoryProgressRepository(), ProgressLogRepository)
    assert isinstance(FakeAnkiExporter(), AnkiExporter)
    assert isinstance(FakeZipExporter(), SessionZipExporter)


def test_import_session_persists_session_and_optional_audio() -> None:
    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    now = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)
    use_case = ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(now),
    )

    created = use_case.execute(
        _sample_command(audio=AudioUpload(filename="dialogue.mp3", content=b"ID3DATA"))
    )

    assert created.session_id == SessionId("2026-W52-D01")
    assert created.has_audio is True
    assert created.created_at == now
    assert sessions.get_by_id(created.session_id) == created
    stored = audio.get(created.session_id)
    assert stored == StoredAudio(filename="audio.mp3", content=b"ID3DATA")


def test_import_session_rejects_duplicate_id() -> None:
    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    use_case = ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(datetime(2026, 12, 23, 18, 0, tzinfo=UTC)),
    )

    use_case.execute(_sample_command())

    with pytest.raises(DuplicateSessionError):
        use_case.execute(_sample_command())


def test_import_session_auto_generates_unique_random_ids() -> None:
    import uuid

    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    use_case = ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(datetime(2026, 12, 23, 18, 0, tzinfo=UTC)),
    )

    def _cmd_without_id() -> ImportSessionCommand:
        return ImportSessionCommand(
            topic="Auto ID topic",
            target_level="B2",
            noticing_focus="Linking",
            turns=(
                DialogueTurn(
                    order=1,
                    speaker="Alex",
                    tone_emotion="friendly",
                    pace="natural",
                    text="Let's grab a quick coffee.",
                    slash_reading="Let's grab / a quick coffee.",
                    cloze_text="Let's {{c1::grab}} a quick coffee.",
                ),
            ),
            speaking_prompt="Order a drink.",
            writing_prompt="Write 3 sentences.",
            wcf_focus="Articles",
        )

    first = use_case.execute(_cmd_without_id())
    second = use_case.execute(_cmd_without_id())

    assert first.session_id != second.session_id
    assert uuid.UUID(first.session_id.value).version == 4
    assert uuid.UUID(second.session_id.value).version == 4
    assert sessions.get_by_id(first.session_id) == first
    assert sessions.get_by_id(second.session_id) == second


def test_import_session_rolls_back_audio_when_repository_save_fails() -> None:
    sessions = InMemorySessionRepository(fail_on_save=True)
    audio = InMemoryAudioStorage()
    use_case = ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(datetime(2026, 12, 23, 18, 0, tzinfo=UTC)),
    )

    with pytest.raises(OSError, match="disk full"):
        use_case.execute(
            _sample_command(audio=AudioUpload(filename="dialogue.wav", content=b"RIFF"))
        )

    assert audio.exists(SessionId("2026-W52-D01")) is False


def test_list_and_get_sessions() -> None:
    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    importer = ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(datetime(2026, 12, 23, 18, 0, tzinfo=UTC)),
    )
    importer.execute(_sample_command("2026-W52-D01"))
    importer.execute(_sample_command("2026-W52-D02"))

    listed = ListSessionsUseCase(session_repository=sessions).execute()
    assert [s.session_id.value for s in listed] == ["2026-W52-D01", "2026-W52-D02"]

    getter = GetSessionUseCase(session_repository=sessions)
    found = getter.execute(SessionId("2026-W52-D01"))
    assert found.session_id == SessionId("2026-W52-D01")

    with pytest.raises(SessionNotFoundError):
        getter.execute(SessionId("2026-W52-D99"))


def test_save_recall_note_requires_existing_session() -> None:
    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    now = datetime(2026, 12, 23, 19, 30, tzinfo=UTC)
    importer = ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(now),
    )
    importer.execute(_sample_command())

    saver = SaveRecallNoteUseCase(
        session_repository=sessions,
        clock=FakeClock(now),
    )
    note = saver.execute(
        SaveRecallNoteCommand(
            session_id=SessionId("2026-W52-D01"),
            content="# Free Recall\r\nAlex suggested grabbing coffee.",
        )
    )
    assert note.content == "# Free Recall\nAlex suggested grabbing coffee."
    assert note.updated_at == now
    assert sessions.get_recall_note(SessionId("2026-W52-D01")) == note

    with pytest.raises(SessionNotFoundError):
        saver.execute(
            SaveRecallNoteCommand(
                session_id=SessionId("missing-session"),
                content="Should fail",
            )
        )


def test_log_progress_uses_session_defaults_and_validates_score() -> None:
    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    progress = InMemoryProgressRepository()
    now = datetime(2026, 12, 23, 20, 0, tzinfo=UTC)
    ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(now),
    ).execute(_sample_command())

    logger = LogProgressUseCase(
        session_repository=sessions,
        progress_repository=progress,
        clock=FakeClock(now),
    )

    entry = logger.execute(
        LogProgressCommand(
            session_id=SessionId("2026-W52-D01"),
            shadowing_pct=85,
            listening_gaps="Missed 'grab a quick'",
            notes="Smooth second pass",
        )
    )
    assert entry.date == date(2026, 12, 23)
    assert entry.topic == "Coffee shop small talk"
    assert entry.wcf_focus == "Articles"
    assert entry.shadowing_pct == 85
    assert progress.list_all() == [entry]

    with pytest.raises(InvalidShadowingScoreError):
        logger.execute(
            LogProgressCommand(
                session_id=SessionId("2026-W52-D01"),
                shadowing_pct=120,
            )
        )

    with pytest.raises(SessionNotFoundError):
        logger.execute(
            LogProgressCommand(
                session_id=SessionId("missing-session"),
                shadowing_pct=50,
            )
        )


def test_export_data_dispatches_all_formats() -> None:
    sessions = InMemorySessionRepository()
    audio = InMemoryAudioStorage()
    progress = InMemoryProgressRepository()
    anki_exporter = FakeAnkiExporter()
    zip_exporter = FakeZipExporter()
    now = datetime(2026, 12, 23, 21, 0, tzinfo=UTC)

    cards = (
        AnkiCandidate(
            front_sentence="Let's <b>grab a quick coffee</b>.",
            target_chunk="grab a quick coffee",
            pronunciation_ipa="<b>/ɡræb ə kwɪk ˈkɔːfi/</b>",
            synonyms="get a coffee fast",
            usage_explanation="Casual way to suggest a short coffee break.",
            audio_turn_order=1,
        ),
    )
    ImportSessionUseCase(
        session_repository=sessions,
        audio_storage=audio,
        clock=FakeClock(now),
    ).execute(
        _sample_command(
            audio=AudioUpload(filename="clip.mp3", content=b"MP3BYTES"),
            anki_candidates=cards,
        )
    )
    SaveRecallNoteUseCase(
        session_repository=sessions,
        clock=FakeClock(now),
    ).execute(
        SaveRecallNoteCommand(
            session_id=SessionId("2026-W52-D01"),
            content="Recalled key chunk.",
        )
    )
    LogProgressUseCase(
        session_repository=sessions,
        progress_repository=progress,
        clock=FakeClock(now),
    ).execute(
        LogProgressCommand(session_id=SessionId("2026-W52-D01"), shadowing_pct=90)
    )

    exporter = ExportDataUseCase(
        session_repository=sessions,
        progress_repository=progress,
        audio_storage=audio,
        anki_exporter=anki_exporter,
        zip_exporter=zip_exporter,
    )

    sid = SessionId("2026-W52-D01")
    csv_export = exporter.execute(ExportFormat.PROGRESS_CSV)
    assert csv_export.filename == "progress.csv"
    assert "text/csv" in csv_export.media_type
    assert b"2026-W52-D01" in csv_export.content

    tsv_export = exporter.execute(ExportFormat.ANKI_TSV, candidates=cards)
    assert tsv_export.filename == "anki.tsv"
    assert b"<b>grab a quick coffee</b>.\t" in tsv_export.content

    session_tsv_export = exporter.execute(ExportFormat.ANKI_TSV, session_id=sid)
    assert session_tsv_export.filename == "2026-W52-D01-anki.tsv"
    assert b"<b>grab a quick coffee</b>.\t" in session_tsv_export.content

    anki_csv_export = exporter.execute(ExportFormat.ANKI_CSV, candidates=cards)
    assert anki_csv_export.filename == "anki.csv"
    assert b'"grab a quick coffee"' in anki_csv_export.content

    session_csv_export = exporter.execute(ExportFormat.ANKI_CSV, session_id=sid)
    assert session_csv_export.filename == "2026-W52-D01-anki.csv"
    assert b'"grab a quick coffee"' in session_csv_export.content

    zip_export = exporter.execute(ExportFormat.SESSION_ZIP, session_id=sid)
    assert zip_export.filename == "2026-W52-D01.zip"
    assert zip_export.media_type == "application/zip"
    assert zip_export.content == b"ZIP:2026-W52-D01"
    assert zip_exporter.last_recall_note is not None
    assert zip_exporter.last_audio == StoredAudio(
        filename="audio.mp3",
        content=b"MP3BYTES",
    )

    with pytest.raises(ValueError, match="session_id is required"):
        exporter.execute(ExportFormat.SESSION_ZIP)

    with pytest.raises(SessionNotFoundError):
        exporter.execute(ExportFormat.ANKI_TSV, session_id=SessionId("missing"))

    with pytest.raises(SessionNotFoundError):
        exporter.execute(ExportFormat.ANKI_CSV, session_id=SessionId("missing"))

    with pytest.raises(SessionNotFoundError):
        exporter.execute(ExportFormat.SESSION_ZIP, session_id=SessionId("missing"))
