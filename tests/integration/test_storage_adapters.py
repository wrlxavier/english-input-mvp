import csv
import io
import json
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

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
    InvalidAudioExtensionError,
    InvalidSessionIdError,
    ProgressEntry,
    RecallNote,
    SessionId,
    StudySession,
)
from infrastructure.storage import (
    ANKI_CSV_COLUMNS,
    ANKI_TSV_DIRECTIVES,
    PROGRESS_CSV_COLUMNS,
    AnkiTsvExporter,
    CsvProgressRepository,
    FileSystemAudioStorage,
    FileSystemSessionRepository,
    SystemClock,
    ZipSessionExporter,
    deserialize_session,
    serialize_session,
)

pytestmark = pytest.mark.integration


class FixedClock:
    def __init__(self, current: datetime) -> None:
        self._current = current

    def now(self) -> datetime:
        return self._current


def _build_session(session_id: str = "2026-W52-D01") -> StudySession:
    return StudySession(
        session_id=SessionId(session_id),
        topic="Negotiating deadlines — café chat",
        target_level="B2",
        noticing_focus="Hedging expressions (e.g., 'kind of', 'might be able to')",
        turns=(
            DialogueTurn(
                order=1,
                speaker="Maya",
                tone_emotion="collaborative",
                pace="natural",
                text="Could we push the demo back to Friday?",
                slash_reading="Could we push / the demo back / to Friday?",
                cloze_text="Could we {{c1::push the demo back}} to Friday?",
                voice_profile="maya-warm",
                start_sec=0.0,
                end_sec=2.8,
            ),
            DialogueTurn(
                order=2,
                speaker="Liam",
                tone_emotion="calm",
                pace="slow",
                text="That works, as long as we lock the scope today.",
                slash_reading="That works, / as long as we lock / the scope today.",
                cloze_text="That works, {{c1::as long as}} we lock the scope today.",
            ),
        ),
        speaking_prompt="Propose a realistic timeline adjustment.",
        writing_prompt="Write a 4-line follow-up summarizing next steps.",
        wcf_focus="Modal verbs and conditionals",
        anki_candidates=(
            AnkiCandidate(
                front_sentence="Could we <b>push the demo back</b> to Friday?",
                target_chunk="push the demo back",
                pronunciation_ipa="<b>/pʊʃ ðə ˈdɛmoʊ bæk/</b>",
                synonyms="delay, reschedule",
                usage_explanation="Soft way to ask to move a planned event later.",
                audio_turn_order=1,
            ),
        ),
        has_audio=False,
        created_at=datetime(2026, 12, 23, 18, 30, tzinfo=UTC),
    )


def test_adapters_satisfy_application_ports(tmp_path: Path) -> None:
    assert isinstance(SystemClock(), Clock)
    assert isinstance(FileSystemSessionRepository(tmp_path), SessionRepository)
    assert isinstance(FileSystemAudioStorage(tmp_path), AudioStorage)
    assert isinstance(CsvProgressRepository(tmp_path), ProgressLogRepository)
    assert isinstance(AnkiTsvExporter(), AnkiExporter)
    assert isinstance(ZipSessionExporter(), SessionZipExporter)


def test_session_repository_round_trip_and_missing_dir_bootstrap(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "nonexistent" / "study_data"
    repo = FileSystemSessionRepository(data_dir)

    assert repo.list_all() == ()
    assert repo.exists(SessionId("2026-W52-D01")) is False
    assert repo.get_by_id(SessionId("2026-W52-D01")) is None

    session_one = _build_session("2026-W52-D01")
    session_two = _build_session("2026-W52-D02")
    repo.save(session_two)
    repo.save(session_one)

    content_file = data_dir / "sessions" / "2026-W52-D01" / "content.json"
    assert content_file.is_file()
    assert repo.exists(session_one.session_id) is True
    assert repo.get_by_id(session_one.session_id) == session_one
    assert [s.session_id.value for s in repo.list_all()] == [
        "2026-W52-D01",
        "2026-W52-D02",
    ]

    note = RecallNote(
        session_id=session_one.session_id,
        content="# Free Recall\nMaya asked to push the demo back.\n",
    )
    assert repo.get_recall_note(session_one.session_id) is None
    repo.save_recall_note(note)

    notes_file = data_dir / "sessions" / "2026-W52-D01" / "notes.md"
    assert notes_file.is_file()
    loaded_note = repo.get_recall_note(session_one.session_id)
    assert loaded_note is not None
    assert loaded_note.content == note.content
    assert loaded_note.updated_at is not None

    # No stray temp files left behind after atomic writes.
    assert list(content_file.parent.glob("*.tmp")) == []


def test_session_repository_blocks_symlink_escape(tmp_path: Path) -> None:
    data_dir = tmp_path / "study_data"
    outside_dir = tmp_path / "outside"
    sessions_dir = data_dir / "sessions"
    outside_dir.mkdir(parents=True)
    sessions_dir.mkdir(parents=True)
    (sessions_dir / "escape-id").symlink_to(outside_dir)

    repo = FileSystemSessionRepository(data_dir)
    with pytest.raises(InvalidSessionIdError, match="escapes"):
        repo.save(_build_session("escape-id"))


def test_audio_storage_saves_replaces_and_protects_paths(tmp_path: Path) -> None:
    data_dir = tmp_path / "study_data"
    storage = FileSystemAudioStorage(data_dir)
    sid = SessionId("2026-W52-D01")

    assert storage.exists(sid) is False
    assert storage.get(sid) is None

    # Untrusted filename containing traversal segments is normalized to audio.mp3.
    stored_name = storage.save(
        sid,
        filename="../../evil-upload.MP3",
        content=b"ID3-MP3-DATA",
    )
    assert stored_name == "audio.mp3"
    assert (data_dir / "sessions" / sid.value / "audio.mp3").is_file()
    assert not (tmp_path / "evil-upload.MP3").exists()
    assert storage.get(sid) == StoredAudio(
        filename="audio.mp3", content=b"ID3-MP3-DATA"
    )

    # Replacing with .wav removes old audio.mp3 so only one active file remains.
    stored_name = storage.save(sid, filename="take2.wav", content=b"RIFF-WAV")
    assert stored_name == "audio.wav"
    assert not (data_dir / "sessions" / sid.value / "audio.mp3").exists()
    assert storage.get(sid) == StoredAudio(filename="audio.wav", content=b"RIFF-WAV")

    # .m4a is also supported.
    assert storage.save(sid, filename="take3.m4a", content=b"FTYP-M4A") == "audio.m4a"
    assert storage.exists(sid) is True

    with pytest.raises(InvalidAudioExtensionError):
        storage.save(sid, filename="voice.ogg", content=b"OGG")

    storage.delete(sid)
    assert storage.exists(sid) is False


def test_progress_repository_bootstrap_escaping_and_atomic_append(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "bootstrap" / "study_data"
    repo = CsvProgressRepository(data_dir)

    assert repo.list_all() == ()
    empty_csv = repo.read_csv_bytes().decode("utf-8")
    assert empty_csv == ",".join(PROGRESS_CSV_COLUMNS) + "\n"

    entry_one = ProgressEntry(
        date=date(2026, 12, 23),
        session_id=SessionId("2026-W52-D01"),
        topic='Deadlines, "scope", and café talks',
        structures_seen='I\'d say "push it back"',
        listening_gaps="Missed linking in 'as long as we'",
        speaking_errors="Omitted article before 'demo'",
        writing_errors="Comma splice in sentence 2",
        wcf_focus="Modals, articles",
        shadowing_pct=85,
        notes="Line 1\nLine 2 with, comma",
    )
    entry_two = ProgressEntry(
        date=date(2026, 12, 24),
        session_id=SessionId("2026-W52-D02"),
        topic="Follow-up sync",
        shadowing_pct=92.5,
        notes="Clean run",
    )

    repo.append(entry_one)
    # Simulate an existing file without a trailing newline before the next append.
    csv_path = data_dir / "progress.csv"
    csv_path.write_bytes(csv_path.read_bytes().rstrip(b"\n"))
    repo.append(entry_two)

    loaded = repo.list_all()
    assert loaded == (entry_one, entry_two)
    assert isinstance(loaded[0].shadowing_pct, int)
    assert loaded[1].shadowing_pct == 92.5

    raw_bytes = repo.read_csv_bytes()
    rows = list(csv.reader(io.StringIO(raw_bytes.decode("utf-8"))))
    assert tuple(rows[0]) == PROGRESS_CSV_COLUMNS
    assert len(rows) == 3
    assert rows[1][2] == 'Deadlines, "scope", and café talks'
    assert rows[1][9] == "Line 1\nLine 2 with, comma"
    assert list(data_dir.glob("*.tmp")) == []


def test_deserialize_session_handles_legacy_and_missing_anki_candidates() -> None:
    session = _build_session("legacy-01")
    legacy_payload = serialize_session(session)
    legacy_payload["anki_candidates"] = [
        {
            "cloze_sentence": "Could we {{c1::push back}} the demo?",
            "target_chunk": "push back",
            "contextual_meaning": "postpone",
        }
    ]
    loaded_legacy = deserialize_session(legacy_payload)
    assert loaded_legacy.anki_candidates == ()

    missing_payload = serialize_session(session)
    missing_payload.pop("anki_candidates")
    loaded_missing = deserialize_session(missing_payload)
    assert loaded_missing.anki_candidates == ()


def test_anki_exporter_outputs_basic_html_tsv_and_csv() -> None:
    exporter = AnkiTsvExporter()
    card_with_synonyms = AnkiCandidate(
        front_sentence="Could we <b>push back</b> the demo?",
        target_chunk="push back",
        pronunciation_ipa="<b>/pʊʃ bæk/</b>",
        synonyms='postpone, "reschedule"',
        usage_explanation="Moves a scheduled event to a later time.",
    )
    # Bypass domain checks to verify exporter defense-in-depth sanitization.
    object.__setattr__(
        card_with_synonyms,
        "front_sentence",
        "Could we <b>push back</b>\tthe\ndemo?",
    )
    card_without_synonyms = AnkiCandidate(
        front_sentence="That works, <b>as long as</b> we ship today.",
        target_chunk="as long as",
        pronunciation_ipa="<b>/æz lɔːŋ æz/</b>",
        synonyms="",
        usage_explanation="Sets a practical condition in a softer tone.",
    )
    candidates = (card_with_synonyms, card_without_synonyms)

    tsv_text = exporter.export_tsv(candidates).decode("utf-8")
    lines = tsv_text.splitlines()
    assert tuple(lines[:3]) == ANKI_TSV_DIRECTIVES
    tsv_rows = list(csv.reader(io.StringIO("\n".join(lines[3:])), delimiter="\t"))
    assert tsv_rows == [
        [
            "Could we <b>push back</b> the demo?",
            '<b>/pʊʃ bæk/</b><br><br><i>Synonyms:</i> postpone, "reschedule"<br><br>'
            "Moves a scheduled event to a later time.",
        ],
        [
            "That works, <b>as long as</b> we ship today.",
            "<b>/æz lɔːŋ æz/</b><br><br>Sets a practical condition in a softer tone.",
        ],
    ]

    csv_text = exporter.export_csv(candidates).decode("utf-8")
    csv_rows = list(csv.reader(io.StringIO(csv_text)))
    assert tuple(csv_rows[0]) == ANKI_CSV_COLUMNS
    assert csv_rows[1][1] == "push back"
    assert csv_rows[2][3] == ""


def test_end_to_end_use_cases_with_filesystem_adapters(tmp_path: Path) -> None:
    data_dir = tmp_path / "study_data"
    session_repo = FileSystemSessionRepository(data_dir)
    audio_storage = FileSystemAudioStorage(data_dir)
    progress_repo = CsvProgressRepository(data_dir)
    anki_exporter = AnkiTsvExporter()
    zip_exporter = ZipSessionExporter()
    clock = FixedClock(datetime(2026, 12, 23, 21, 0, tzinfo=UTC))

    base = _build_session("2026-W52-D01")
    imported = ImportSessionUseCase(
        session_repository=session_repo,
        audio_storage=audio_storage,
        clock=clock,
    ).execute(
        ImportSessionCommand(
            session_id=base.session_id,
            topic=base.topic,
            target_level=base.target_level,
            noticing_focus=base.noticing_focus,
            turns=base.turns,
            speaking_prompt=base.speaking_prompt,
            writing_prompt=base.writing_prompt,
            wcf_focus=base.wcf_focus,
            anki_candidates=base.anki_candidates,
            audio=AudioUpload(filename="session.mp3", content=b"ID3-AUDIO"),
        )
    )
    assert imported.has_audio is True

    assert (
        GetSessionUseCase(session_repository=session_repo).execute(base.session_id)
        == imported
    )
    assert ListSessionsUseCase(session_repository=session_repo).execute() == (imported,)

    SaveRecallNoteUseCase(
        session_repository=session_repo,
        clock=clock,
    ).execute(
        SaveRecallNoteCommand(
            session_id=base.session_id,
            content="## Recall\nPush the demo back to Friday.",
        )
    )

    LogProgressUseCase(
        session_repository=session_repo,
        progress_repository=progress_repo,
        clock=clock,
    ).execute(
        LogProgressCommand(
            session_id=base.session_id,
            shadowing_pct=88,
            notes="Good intonation",
        )
    )

    exporter = ExportDataUseCase(
        session_repository=session_repo,
        progress_repository=progress_repo,
        audio_storage=audio_storage,
        anki_exporter=anki_exporter,
        zip_exporter=zip_exporter,
    )

    zip_result = exporter.execute(ExportFormat.SESSION_ZIP, session_id=base.session_id)
    assert zip_result.filename == "2026-W52-D01.zip"

    with zipfile.ZipFile(io.BytesIO(zip_result.content), mode="r") as zf:
        names = set(zf.namelist())
        assert names == {
            "2026-W52-D01/content.json",
            "2026-W52-D01/notes.md",
            "2026-W52-D01/audio.mp3",
        }
        parsed = json.loads(zf.read("2026-W52-D01/content.json").decode("utf-8"))
        assert deserialize_session(parsed) == imported
        assert zf.read("2026-W52-D01/notes.md").decode("utf-8").startswith("## Recall")
        assert zf.read("2026-W52-D01/audio.mp3") == b"ID3-AUDIO"

    tsv_result = exporter.execute(
        ExportFormat.ANKI_TSV,
        session_id=base.session_id,
    )
    assert tsv_result.filename == "2026-W52-D01-anki.tsv"
    assert b"<b>push the demo back</b>" in tsv_result.content
    assert b"#notetype:Basic" in tsv_result.content

    progress_result = exporter.execute(ExportFormat.PROGRESS_CSV)
    assert b"2026-W52-D01" in progress_result.content
