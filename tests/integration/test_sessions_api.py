import csv
import io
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
                "start_sec": 0.0,
                "end_sec": 2.4,
            },
            {
                "order": 2,
                "speaker": "Liam",
                "tone_emotion": "calm",
                "pace": "slow",
                "text": "That works, as long as we lock the scope today.",
                "slash_reading": "That works, / as long as we lock / the scope today.",
                "cloze_text": "That works, {{c1::as long as}} we lock the scope today.",
                "voice_profile": "voice_slot_B",
                "start_sec": 2.9,
                "end_sec": 5.5,
            },
        ],
        "speaking_prompt": "Propose a realistic timeline adjustment.",
        "writing_prompt": "Write a short follow-up email.",
        "wcf_focus": "Modal verbs and conditionals",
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


def test_health_endpoint_returns_ok_and_correlation_id(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    response = client.get("/health", headers={"X-Correlation-ID": "req-123"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Correlation-ID"] == "req-123"


def test_import_list_and_get_session_with_audio(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    audio_bytes = b"0123456789ABCDEF" * 4

    create_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload())},
        files={"audio_file": ("dialogue.mp3", audio_bytes, "audio/mpeg")},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["session_id"] == "2026-W52-D01"
    assert created["has_audio"] is True
    assert len(created["turns"]) == 2
    assert created["created_at"] == "2026-12-23T18:00:00Z"

    list_resp = client.get("/api/v1/sessions")
    assert list_resp.status_code == 200
    assert list_resp.json() == [
        {
            "session_id": "2026-W52-D01",
            "topic": "Negotiating deadlines",
            "target_level": "B2",
            "noticing_focus": "Hedging expressions",
            "turn_count": 2,
            "anki_candidate_count": 0,
            "has_audio": True,
            "created_at": "2026-12-23T18:00:00Z",
        }
    ]

    get_resp = client.get("/api/v1/sessions/2026-W52-D01")
    assert get_resp.status_code == 200
    assert get_resp.json() == created


def test_import_session_auto_generates_unique_random_session_id(tmp_path: Path) -> None:
    import uuid

    client = _make_client(tmp_path)
    omitted_payload = _sample_payload()
    omitted_payload.pop("session_id")
    blank_payload = _sample_payload()
    blank_payload["session_id"] = "   "

    first_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(omitted_payload)},
    )
    second_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(blank_payload)},
    )

    assert first_resp.status_code == 201
    assert second_resp.status_code == 201
    first_id = first_resp.json()["session_id"]
    second_id = second_resp.json()["session_id"]
    assert first_id != second_id
    assert uuid.UUID(first_id).version == 4
    assert uuid.UUID(second_id).version == 4
    assert client.get(f"/api/v1/sessions/{first_id}").status_code == 200
    assert client.get(f"/api/v1/sessions/{second_id}").status_code == 200


def test_import_session_strips_markdown_code_fences(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    raw = f"\n  ```json\n{json.dumps(_sample_payload('fenced-01'), indent=2)}\n```  \n"

    response = client.post("/api/v1/sessions", data={"payload_json": raw})

    assert response.status_code == 201
    body = response.json()
    assert body["session_id"] == "fenced-01"
    assert body["has_audio"] is False


def test_import_session_rejects_malformed_and_non_object_json(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    bad_json = client.post("/api/v1/sessions", data={"payload_json": "{not valid json"})
    assert bad_json.status_code == 400
    assert bad_json.json()["code"] == "INVALID_JSON"

    empty_json = client.post("/api/v1/sessions", data={"payload_json": "   \n  "})
    assert empty_json.status_code == 400
    assert empty_json.json()["code"] == "INVALID_JSON"

    array_json = client.post("/api/v1/sessions", data={"payload_json": "[1, 2, 3]"})
    assert array_json.status_code == 400
    assert array_json.json()["code"] == "INVALID_JSON"


def test_import_session_maps_validation_and_domain_errors(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    missing_fields = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps({"session_id": "missing-01"})},
    )
    assert missing_fields.status_code == 422
    assert missing_fields.json()["code"] == "VALIDATION_ERROR"
    assert len(missing_fields.json()["errors"]) > 0

    invalid_id = _sample_payload("bad/id")
    bad_id_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(invalid_id)},
    )
    assert bad_id_resp.status_code == 400
    assert bad_id_resp.json()["code"] == "INVALID_SESSION_ID"

    dup_turn = _sample_payload("dup-turn-01")
    dup_turn["turns"][1]["order"] = 1
    dup_turn_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(dup_turn)},
    )
    assert dup_turn_resp.status_code == 422
    assert dup_turn_resp.json()["code"] == "DOMAIN_VALIDATION_ERROR"

    bad_ext_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("bad-audio-01"))},
        files={"audio_file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext_resp.status_code == 400
    assert bad_ext_resp.json()["code"] == "INVALID_AUDIO_EXTENSION"

    empty_audio_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("empty-audio-01"))},
        files={"audio_file": ("clip.mp3", b"", "audio/mpeg")},
    )
    assert empty_audio_resp.status_code == 400
    assert empty_audio_resp.json()["code"] == "EMPTY_AUDIO_FILE"


def test_import_session_rejects_duplicate_session_id(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    payload = json.dumps(_sample_payload("dup-01"))

    first = client.post("/api/v1/sessions", data={"payload_json": payload})
    second = client.post("/api/v1/sessions", data={"payload_json": payload})

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["code"] == "DUPLICATE_SESSION"


def test_audio_streaming_supports_full_and_range_requests(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    audio_bytes = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("audio-01"))},
        files={"audio_file": ("clip.wav", audio_bytes, "audio/wav")},
    )

    full = client.get("/api/v1/sessions/audio-01/audio")
    assert full.status_code == 200
    assert full.content == audio_bytes
    assert full.headers["content-type"] == "audio/wav"
    assert full.headers["accept-ranges"] == "bytes"
    assert full.headers["content-length"] == str(len(audio_bytes))

    partial = client.get(
        "/api/v1/sessions/audio-01/audio",
        headers={"Range": "bytes=0-9"},
    )
    assert partial.status_code == 206
    assert partial.content == b"0123456789"
    assert partial.headers["content-range"] == f"bytes 0-9/{len(audio_bytes)}"
    assert partial.headers["content-length"] == "10"

    open_ended = client.get(
        "/api/v1/sessions/audio-01/audio",
        headers={"Range": "bytes=30-"},
    )
    assert open_ended.status_code == 206
    assert open_ended.content == audio_bytes[30:]

    suffix = client.get(
        "/api/v1/sessions/audio-01/audio",
        headers={"Range": "bytes=-4"},
    )
    assert suffix.status_code == 206
    assert suffix.content == audio_bytes[-4:]

    invalid = client.get(
        "/api/v1/sessions/audio-01/audio",
        headers={"Range": "bytes=999-1000"},
    )
    assert invalid.status_code == 416
    assert invalid.headers["content-range"] == f"bytes */{len(audio_bytes)}"


def test_audio_and_session_not_found_and_invalid_id(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("no-audio-01"))},
    )

    missing_session = client.get("/api/v1/sessions/missing-99")
    assert missing_session.status_code == 404

    invalid_id = client.get("/api/v1/sessions/..hidden")
    assert invalid_id.status_code == 400

    missing_audio = client.get("/api/v1/sessions/no-audio-01/audio")
    assert missing_audio.status_code == 404
    assert missing_audio.json()["code"] == "AUDIO_NOT_FOUND"

    missing_session_audio = client.get("/api/v1/sessions/missing-99/audio")
    assert missing_session_audio.status_code == 404


def test_save_recall_note_and_log_progress(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(_sample_payload("study-01"))},
    )

    recall = client.post(
        "/api/v1/sessions/study-01/recall",
        json={"content": "Line one\r\nLine two"},
    )
    assert recall.status_code == 200
    assert recall.json() == {
        "session_id": "study-01",
        "content": "Line one\nLine two",
        "updated_at": "2026-12-23T18:00:00Z",
    }
    notes_path = tmp_path / "study_data" / "sessions" / "study-01" / "notes.md"
    assert notes_path.read_text(encoding="utf-8") == "Line one\nLine two"

    log = client.post(
        "/api/v1/sessions/study-01/log",
        json={
            "shadowing_pct": 87.5,
            "structures_seen": "push back, as long as",
            "listening_gaps": "weak form of 'could'",
            "notes": "Smooth on round 4",
        },
    )
    assert log.status_code == 201
    assert log.json() == {
        "date": "2026-12-23",
        "session_id": "study-01",
        "topic": "Negotiating deadlines",
        "structures_seen": "push back, as long as",
        "listening_gaps": "weak form of 'could'",
        "speaking_errors": "",
        "writing_errors": "",
        "wcf_focus": "Modal verbs and conditionals",
        "shadowing_pct": 87.5,
        "notes": "Smooth on round 4",
    }

    csv_path = tmp_path / "study_data" / "progress.csv"
    rows = list(csv.DictReader(io.StringIO(csv_path.read_text(encoding="utf-8"))))
    assert len(rows) == 1
    assert rows[0]["session_id"] == "study-01"
    assert rows[0]["shadowing_pct"] == "87.5"

    bad_score = client.post(
        "/api/v1/sessions/study-01/log",
        json={"shadowing_pct": 120},
    )
    assert bad_score.status_code == 422

    missing_recall = client.post(
        "/api/v1/sessions/missing-99/recall",
        json={"content": "note"},
    )
    assert missing_recall.status_code == 404

    missing_log = client.post(
        "/api/v1/sessions/missing-99/log",
        json={"shadowing_pct": 50},
    )
    assert missing_log.status_code == 404


def test_import_session_persists_anki_candidates_and_validates_them(
    tmp_path: Path,
) -> None:
    client = _make_client(tmp_path)
    payload = _sample_payload("with-cards-01")
    payload["anki_candidates"] = [
        {
            "front_sentence": "Could we <b>push the demo back</b> to Friday?",
            "target_chunk": "push the demo back",
            "pronunciation_ipa": "<b>/pʊʃ ðə ˈdɛmoʊ bæk/</b>",
            "synonyms": "delay the demo",
            "usage_explanation": "Soft way to propose postponing a demo.",
            "audio_turn_order": 1,
        },
        {
            "front_sentence": "That works, <b>as long as</b> we lock the scope.",
            "target_chunk": "as long as",
            "pronunciation_ipa": "<b>/æz lɔːŋ æz/</b>",
            "synonyms": "",
            "usage_explanation": "Introduces a practical condition for agreement.",
            "audio_turn_order": 2,
        },
    ]

    create_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(payload)},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert len(created["anki_candidates"]) == 2
    assert created["anki_candidates"][1]["synonyms"] == ""

    list_resp = client.get("/api/v1/sessions")
    assert list_resp.status_code == 200
    assert list_resp.json()[0]["anki_candidate_count"] == 2

    # Unknown audio_turn_order is rejected with domain validation error.
    bad_turn_payload = _sample_payload("bad-card-turn")
    bad_turn_payload["anki_candidates"] = [
        {
            "front_sentence": "Could we <b>push the demo back</b>?",
            "target_chunk": "push the demo back",
            "pronunciation_ipa": "<b>/pʊʃ ðə ˈdɛmoʊ bæk/</b>",
            "synonyms": "",
            "usage_explanation": "Propose postponing.",
            "audio_turn_order": 99,
        }
    ]
    bad_turn_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(bad_turn_payload)},
    )
    assert bad_turn_resp.status_code == 422
    assert bad_turn_resp.json()["code"] == "DOMAIN_VALIDATION_ERROR"

    # Cloze syntax inside anki_candidates is rejected.
    cloze_card_payload = _sample_payload("cloze-card-01")
    cloze_card_payload["anki_candidates"] = [
        {
            "front_sentence": "Could we {{c1::push the demo back}}?",
            "target_chunk": "push the demo back",
            "pronunciation_ipa": "<b>/pʊʃ ðə ˈdɛmoʊ bæk/</b>",
            "synonyms": "",
            "usage_explanation": "Propose postponing.",
        }
    ]
    cloze_resp = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(cloze_card_payload)},
    )
    assert cloze_resp.status_code == 422
    assert cloze_resp.json()["code"] == "DOMAIN_VALIDATION_ERROR"
