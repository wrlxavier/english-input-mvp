import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infrastructure.config.settings import Settings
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
        "noticing_focus": "Hedging expressions and conditional boundary setting",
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
                "start_sec": 0.0,
                "end_sec": 2.4,
            },
            {
                "order": 2,
                "speaker": "Liam",
                "tone_emotion": "calm",
                "pace": "natural",
                "text": "That works, as long as we lock the scope today.",
                "slash_reading": "That works, / as long as we lock / the scope today.",
                "cloze_text": "That works, {{c1::as long as}} we lock the scope today.",
                "voice_profile": "voice_slot_B",
                "start_sec": 2.9,
                "end_sec": 5.5,
            },
        ],
        "speaking_prompt": "Negotiate a two-day extension on a deliverable.",
        "writing_prompt": "Write a 4-sentence Slack update confirming the deadline.",
        "wcf_focus": "Modal verbs and first conditional structures",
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
    fixed_clock = FixedClock(datetime(2026, 12, 23, 18, 0, tzinfo=UTC))
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        STUDY_DATA_DIR=tmp_path / "study_data",
    )
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_clock] = lambda: fixed_clock
    return TestClient(app)


def test_home_page_renders_empty_state_and_export_link(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "No study sessions yet" in response.text
    assert "/import" in response.text
    assert "/api/v1/export/progress.csv" in response.text


def test_home_page_lists_sessions_with_badges_and_links(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("with-audio-01"))},
        files={"audio_file": ("dialogue.mp3", b"ID3fakeaudio", "audio/mpeg")},
    )
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("no-audio-01"))},
    )

    response = client.get("/")

    assert response.status_code == 200
    body = response.text
    assert "with-audio-01" in body
    assert "no-audio-01" in body
    assert "Negotiating deadlines" in body
    assert "B2" in body
    assert "Audio" in body
    assert "No audio" in body
    assert "/study/with-audio-01" in body
    assert "/api/v1/export/sessions/with-audio-01/anki.tsv" in body
    assert "/api/v1/export/sessions/with-audio-01/bundle.zip" in body


def test_import_page_renders_json_and_audio_inputs(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    response = client.get("/import")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    body = response.text
    assert 'id="import-session-form"' in body
    assert 'name="payload_json"' in body
    assert 'type="file"' in body
    assert ".mp3,.wav,.m4a" in body
    assert 'id="import-feedback"' in body


def test_static_assets_are_served(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    css = client.get("/static/styles.css")
    js = client.get("/static/app.js")

    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
