import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infrastructure.config.settings import Settings
from infrastructure.storage import PROGRESS_CSV_COLUMNS
from presentation.dependencies import get_app_settings, get_clock
from presentation.main import create_app

pytestmark = pytest.mark.integration


class FixedClock:
    def __init__(self, current: datetime) -> None:
        self._current = current

    def now(self) -> datetime:
        return self._current


def _sample_payload(session_id: str = "2026-W52-D01") -> dict[str, Any]:
    return {
        "session_id": session_id,
        "topic": "Negotiating deadlines",
        "target_level": "B2",
        "noticing_focus": "Hedging expressions",
        "turns": [
            {
                "order": 1,
                "speaker": "Maya",
                "tone_emotion": "collaborative",
                "pace": "natural",
                "text": "Could we push the demo back to Friday?",
                "slash_reading": "Could we push / the demo back / to Friday?",
                "cloze_text": "Could we {{c1::push the demo back}} to Friday?",
                "voice_profile": "voice_slot_A",
            }
        ],
        "speaking_prompt": "Propose a timeline adjustment.",
        "writing_prompt": "Summarize next steps.",
        "wcf_focus": "Modal verbs",
        "anki_candidates": [
            {
                "cloze_sentence": "Could we {{c1::push the demo back}} to Friday?",
                "target_chunk": "push the demo back",
                "contextual_meaning": "postpone something to a later date",
                "audio_turn_order": 1,
            }
        ],
    }


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app()
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        STUDY_DATA_DIR=tmp_path / "study_data",
    )
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_clock] = lambda: FixedClock(
        datetime(2026, 12, 23, 18, 0, tzinfo=UTC)
    )
    return TestClient(app)


def test_export_progress_csv_empty_and_populated(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    empty_resp = client.get("/api/v1/export/progress.csv")
    assert empty_resp.status_code == 200
    assert empty_resp.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        empty_resp.headers["content-disposition"]
        == 'attachment; filename="progress.csv"'
    )
    empty_rows = list(csv.reader(io.StringIO(empty_resp.text)))
    assert empty_rows == [list(PROGRESS_CSV_COLUMNS)]

    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("exp-01"))},
    )
    client.post(
        "/api/v1/sessions/exp-01/log",
        json={"shadowing_pct": 90, "notes": "Clear rhythm, minimal hesitation"},
    )

    resp = client.get("/api/v1/export/progress.csv")
    assert resp.status_code == 200
    assert resp.headers["content-length"] == str(len(resp.content))
    rows = list(csv.DictReader(io.StringIO(resp.text)))
    assert len(rows) == 1
    assert rows[0]["session_id"] == "exp-01"
    assert rows[0]["date"] == "2026-12-23"
    assert rows[0]["shadowing_pct"] == "90"
    assert rows[0]["notes"] == "Clear rhythm, minimal hesitation"


def test_export_anki_tsv_headers_and_payload(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("anki-01"))},
    )

    resp = client.get("/api/v1/export/sessions/anki-01/anki.tsv")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "text/tab-separated-values; charset=utf-8"
    assert (
        resp.headers["content-disposition"] == 'attachment; filename="anki-01-anki.tsv"'
    )
    rows = list(csv.reader(io.StringIO(resp.text), delimiter="\t"))
    assert rows == [
        [
            "Could we {{c1::push the demo back}} to Friday?",
            "push the demo back",
            "postpone something to a later date",
            "session:anki-01 turn:1",
        ]
    ]

    assert client.get("/api/v1/export/sessions/missing-01/anki.tsv").status_code == 404
    assert client.get("/api/v1/export/sessions/bad..id/anki.tsv").status_code == 400


def test_export_bundle_zip_with_and_without_optional_files(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    audio_bytes = b"ID3-fake-mp3-content"
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("zip-full"))},
        files={"audio_file": ("dialogue.mp3", audio_bytes, "audio/mpeg")},
    )
    client.post(
        "/api/v1/sessions/zip-full/recall",
        json={"content": "# Free recall\nPushed the demo back.\n"},
    )

    full_resp = client.get("/api/v1/export/sessions/zip-full/bundle.zip")
    assert full_resp.status_code == 200
    assert full_resp.headers["content-type"] == "application/zip"
    assert (
        full_resp.headers["content-disposition"]
        == 'attachment; filename="zip-full.zip"'
    )
    with zipfile.ZipFile(io.BytesIO(full_resp.content)) as archive:
        assert sorted(archive.namelist()) == [
            "zip-full/audio.mp3",
            "zip-full/content.json",
            "zip-full/notes.md",
        ]
        loaded = json.loads(archive.read("zip-full/content.json").decode("utf-8"))
        assert loaded["session_id"] == "zip-full"
        assert archive.read("zip-full/notes.md").decode("utf-8") == (
            "# Free recall\nPushed the demo back.\n"
        )
        assert archive.read("zip-full/audio.mp3") == audio_bytes

    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("zip-min"))},
    )
    min_resp = client.get("/api/v1/export/sessions/zip-min/bundle.zip")
    assert min_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(min_resp.content)) as archive:
        assert archive.namelist() == ["zip-min/content.json"]

    assert (
        client.get("/api/v1/export/sessions/missing-01/bundle.zip").status_code == 404
    )
    assert client.get("/api/v1/export/sessions/bad..id/bundle.zip").status_code == 400
