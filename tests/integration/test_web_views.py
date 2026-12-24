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
    assert "/api/v1/export/sessions/with-audio-01/bundle.zip" in body
    assert "/api/v1/export/sessions/with-audio-01/anki.tsv" in body
    assert "0 cards" in body


def test_prompts_page_renders_prompt_builder_fields_and_templates(
    tmp_path: Path,
) -> None:
    client = _make_client(tmp_path)

    response = client.get("/prompts")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    body = response.text
    assert 'href="/prompts"' in body
    assert 'id="weekly-prompt-form"' in body
    assert 'id="anki-prompt-form"' in body
    anki_panel_start = body.index('id="prompt-panel-anki"')
    anki_panel_tag_end = body.index(">", anki_panel_start)
    assert "hidden" in body[anki_panel_start:anki_panel_tag_end]

    css_body = client.get("/static/styles.css").text
    assert "[hidden]" in css_body
    assert "display: none !important" in css_body
    assert 'name="session_id"' not in body
    assert 'name="topic"' in body
    assert 'name="target_level"' in body
    assert 'name="noticing_focus"' in body
    assert 'name="recent_progress_csv"' in body
    assert 'name="speaker_slots"' in body
    assert 'id="load-progress-csv-btn"' in body
    assert 'name="target_chunks"' in body
    assert 'id="wp-preview"' in body
    assert 'id="ap-preview"' in body
    assert 'id="wp-copy-btn"' in body
    assert 'id="ap-copy-btn"' in body
    assert 'id="prompt-builder-data"' in body
    assert "{{SESSION_ID}}" not in body
    assert "{{TARGET_TOPIC}}" in body
    assert "{{TARGET_CHUNKS}}" in body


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


def test_study_page_renders_five_steps_and_audio_player(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("study-audio-01"))},
        files={"audio_file": ("dialogue.mp3", b"ID3fakeaudio", "audio/mpeg")},
    )

    response = client.get("/study/study-audio-01")

    assert response.status_code == 200
    body = response.text
    assert 'id="audio-bar"' in body
    assert "/api/v1/export/sessions/study-audio-01/anki.tsv" in body
    assert 'src="/api/v1/sessions/study-audio-01/audio"' in body
    for rate in ("0.75x", "0.9x", "1.0x", "1.15x", "1.25x"):
        assert rate in body
    for step in ("cloze", "slash", "mumbling", "parallel", "shadowing"):
        assert f'data-step="{step}"' in body
    assert 'id="cloze-check-btn"' in body
    assert 'id="cloze-copy-eval-btn"' in body
    copy_btn_start = body.index('id="cloze-copy-eval-btn"')
    copy_btn_end = body.index(">", copy_btn_start)
    assert "hidden" in body[copy_btn_start:copy_btn_end]
    assert "Copy AI Evaluation Prompt" in body
    assert '"wcf_focus": "Modal verbs and first conditional structures"' in body
    assert "Maya" in body
    assert "collaborative" in body
    assert "Could we push" in body

    # Mumbling and Pure Shadowing panels must not embed transcript text,
    # and Active Reading starts hidden so transcript cannot leak passively.
    mumbling_start = body.index('id="panel-mumbling"')
    parallel_start = body.index('id="panel-parallel"')
    shadowing_start = body.index('id="panel-shadowing"')
    reading_start = body.index('id="reading-workspace"')
    assert "Could we push" not in body[mumbling_start:parallel_start]
    assert "Could we push" not in body[shadowing_start:reading_start]
    reading_tag_end = body.index(">", reading_start)
    assert "hidden" in body[reading_start:reading_tag_end]


def test_study_page_hides_audio_player_when_no_audio(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("study-silent-01"))},
    )

    response = client.get("/study/study-silent-01")

    assert response.status_code == 200
    assert 'id="audio-bar"' not in response.text
    assert 'id="session-audio"' not in response.text
    assert "No audio" in response.text


def test_study_page_returns_html_400_and_404_errors(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    missing = client.get("/study/does-not-exist")
    assert missing.status_code == 404
    assert "text/html" in missing.headers["content-type"]
    assert "Session not found" in missing.text

    invalid = client.get("/study/..invalid")
    assert invalid.status_code == 400
    assert "text/html" in invalid.headers["content-type"]
    assert "Invalid session ID" in invalid.text


def test_study_page_renders_noticing_recall_prompts_and_log_form(
    tmp_path: Path,
) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("reading-01"))},
    )
    client.post(
        "/api/v1/sessions/reading-01/recall",
        json={"content": "Previous saved recall draft"},
    )

    response = client.get("/study/reading-01")

    assert response.status_code == 200
    body = response.text
    assert 'id="noticing-banner"' in body
    assert "Hedging expressions and conditional boundary setting" in body
    assert 'id="recall-start-btn"' in body
    assert 'id="recall-save-btn"' in body
    assert 'id="recall-textarea"' in body
    assert "Previous saved recall draft" in body
    assert "Negotiate a two-day extension on a deliverable." in body
    assert "Write a 4-sentence Slack update confirming the deadline." in body
    assert "Modal verbs and first conditional structures" in body
    assert 'id="progress-log-form"' in body
    assert 'name="shadowing_pct"' in body
    assert 'name="listening_gaps"' in body
    assert 'name="speaking_errors"' in body
    assert 'name="writing_errors"' in body
    assert 'name="notes"' in body
    assert 'id="log-feedback"' in body


def test_study_page_renders_contextual_study_guide_and_triggers(
    tmp_path: Path,
) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("guide-01"))},
    )

    response = client.get("/study/guide-01")

    assert response.status_code == 200
    body = response.text
    assert 'id="study-guide-open-btn"' in body
    assert "How it works (?)" in body
    assert 'id="study-guide-dialog"' in body
    for topic in (
        "overview",
        "cloze",
        "slash",
        "mumbling",
        "parallel",
        "shadowing",
        "noticing",
        "recall",
    ):
        assert f'data-help-topic="{topic}"' in body
        assert f'data-guide-section="{topic}"' in body
    for concept in (
        "Declarative vs. Procedural",
        "i + 1",
        "80/20",
        "Takizawa, 2002",
        "Baddeley",
        "Schmidt, 1990",
        "Ellis",
        "Roediger &amp; Karpicke, 2006",
    ):
        assert concept in body
