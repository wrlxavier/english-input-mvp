"""Integration tests for the stateless material bundle generation API."""

import io
import json
import zipfile
from typing import Any

import pytest
from fastapi.testclient import TestClient

from application import (
    AUDIO_FILENAME,
    AUDIO_PARTS_DIR,
    CLOZE_PDF_FILENAME,
    EXPOSURE_JSON_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    MATERIAL_JSON_FILENAME,
    PROMPT_OPTIONS_FILENAME,
    PROMPT_TEXT_FILENAME,
    AudioConfigurationError,
    AudioSynthesisError,
    SynthesizedAudio,
)
from domain import StudyMaterial
from presentation.dependencies import get_audio_synthesizer
from presentation.main import create_app

pytestmark = pytest.mark.integration


class FakeAudioSynthesizer:
    def __init__(
        self,
        *,
        payload: bytes = b"ID3-fake-mp3-audio",
        turn_clips: tuple[tuple[str, bytes], ...] = (
            ("turn_01.mp3", b"clip-1"),
            ("turn_02.mp3", b"clip-2"),
        ),
        error: Exception | None = None,
    ) -> None:
        self._payload = payload
        self._turn_clips = turn_clips
        self._error = error
        self.calls: list[StudyMaterial] = []

    def synthesize(self, material: StudyMaterial) -> SynthesizedAudio:
        self.calls.append(material)
        if self._error is not None:
            raise self._error
        return SynthesizedAudio(
            merged_mp3=self._payload,
            turn_clips=self._turn_clips,
        )


def _sample_payload() -> dict[str, Any]:
    return {
        "topic": "Negotiating deadlines in a sprint review",
        "target_level": "B2",
        "noticing_focus": "Hedging expressions",
        "turns": [
            {
                "order": 1,
                "speaker": "Maya",
                "tone_emotion": "slightly hesitant",
                "pace": "natural",
                "text": "Could we push the demo back to Friday?",
                "slash_reading": "Could we push / the demo back to Friday?",
                "cloze_text": "Could we {{c1::push the demo back}} to Friday?",
                "voice_profile": "voice_slot_B",
            },
            {
                "order": 2,
                "speaker": "David",
                "tone_emotion": "calm",
                "pace": "natural",
                "text": "That works for me, as long as we lock the scope.",
                "slash_reading": "That works for me, / as long as we lock the scope.",
                "cloze_text": (
                    "That works for me, {{c1::as long as}} we lock the scope."
                ),
                "voice_profile": "voice_slot_C",
            },
        ],
    }


def _make_client(audio_synthesizer: FakeAudioSynthesizer | None = None) -> TestClient:
    app = create_app()
    fake = (
        audio_synthesizer if audio_synthesizer is not None else FakeAudioSynthesizer()
    )
    app.dependency_overrides[get_audio_synthesizer] = lambda: fake
    return TestClient(app)


def test_health_endpoint_stays_intact() -> None:
    client = _make_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_generate_bundle_preserves_prompt_artifacts_and_audio_parts() -> None:
    fake_audio = FakeAudioSynthesizer(payload=b"ID3-dialogue")
    client = _make_client(fake_audio)
    raw_material = _sample_payload()
    fenced = f"```json\n{json.dumps(raw_material, indent=2)}\n```"
    prompt_options = {
        "topic": "Negotiating deadlines in a sprint review",
        "target_level": "B2",
        "speakers_count": 2,
        "turns_count": 2,
        "noticing_focus": "Hedging expressions",
        "extra_instructions": None,
    }

    response = client.post(
        "/api/v1/materials/generate",
        data={
            "payload_json": fenced,
            "prompt_options_json": json.dumps(prompt_options),
            "generated_prompt": "Assembled external chatbot prompt.",
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="negotiating-deadlines-in-a-sprint-review.zip"'
    )
    assert len(fake_audio.calls) == 1

    with zipfile.ZipFile(io.BytesIO(response.content), mode="r") as archive:
        assert archive.namelist() == [
            AUDIO_FILENAME,
            CLOZE_PDF_FILENAME,
            FULL_TEXT_PDF_FILENAME,
            PROMPT_OPTIONS_FILENAME,
            PROMPT_TEXT_FILENAME,
            MATERIAL_JSON_FILENAME,
            EXPOSURE_JSON_FILENAME,
            f"{AUDIO_PARTS_DIR}/turn_01.mp3",
            f"{AUDIO_PARTS_DIR}/turn_02.mp3",
        ]
        assert archive.read(AUDIO_FILENAME) == b"ID3-dialogue"
        assert archive.read(CLOZE_PDF_FILENAME).startswith(b"%PDF-")
        assert archive.read(FULL_TEXT_PDF_FILENAME).startswith(b"%PDF-")
        assert json.loads(archive.read(PROMPT_OPTIONS_FILENAME)) == prompt_options
        assert (
            archive.read(PROMPT_TEXT_FILENAME)
            == b"Assembled external chatbot prompt.\n"
        )
        assert json.loads(archive.read(MATERIAL_JSON_FILENAME)) == raw_material
        exposure_data = json.loads(archive.read(EXPOSURE_JSON_FILENAME))
        assert exposure_data["exposure_status"] == "generated"
        assert exposure_data["topic"] == raw_material["topic"]
        assert exposure_data["metadata_source"] == "fallback"
        assert exposure_data["vocabulary"] == ["push the demo back", "as long as"]
        assert archive.read(f"{AUDIO_PARTS_DIR}/turn_01.mp3") == b"clip-1"
        assert archive.read(f"{AUDIO_PARTS_DIR}/turn_02.mp3") == b"clip-2"


def test_generate_bundle_accepts_json_wrapper_and_direct_json_object() -> None:
    client = _make_client()
    raw_payload = _sample_payload()

    wrapper_resp = client.post(
        "/api/v1/materials/generate",
        json={
            "payload_json": f"```json\n{json.dumps(raw_payload)}\n```",
            "prompt_options_json": {"speakers_count": 2},
            "generated_prompt": "Wrapper prompt",
        },
    )
    direct_resp = client.post(
        "/api/v1/materials/generate",
        json=raw_payload,
    )

    assert wrapper_resp.status_code == 200
    assert direct_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(wrapper_resp.content), mode="r") as archive:
        assert PROMPT_OPTIONS_FILENAME in archive.namelist()
        assert PROMPT_TEXT_FILENAME in archive.namelist()
        assert MATERIAL_JSON_FILENAME in archive.namelist()
        assert f"{AUDIO_PARTS_DIR}/turn_01.mp3" in archive.namelist()

    with zipfile.ZipFile(io.BytesIO(direct_resp.content), mode="r") as archive:
        assert archive.namelist() == [
            AUDIO_FILENAME,
            CLOZE_PDF_FILENAME,
            FULL_TEXT_PDF_FILENAME,
            MATERIAL_JSON_FILENAME,
            EXPOSURE_JSON_FILENAME,
            f"{AUDIO_PARTS_DIR}/turn_01.mp3",
            f"{AUDIO_PARTS_DIR}/turn_02.mp3",
        ]


def test_generate_bundle_rejects_malformed_and_invalid_payloads() -> None:
    client = _make_client()

    bad_json = client.post(
        "/api/v1/materials/generate",
        data={"payload_json": "{not-valid-json"},
    )
    assert bad_json.status_code == 400
    assert bad_json.json()["code"] == "INVALID_JSON"

    bad_options = client.post(
        "/api/v1/materials/generate",
        data={
            "payload_json": json.dumps(_sample_payload()),
            "prompt_options_json": "{bad",
        },
    )
    assert bad_options.status_code == 400
    assert bad_options.json()["code"] == "INVALID_JSON"

    empty_form = client.post(
        "/api/v1/materials/generate",
        data={"payload_json": "   "},
    )
    assert empty_form.status_code == 400
    assert empty_form.json()["code"] == "INVALID_JSON"

    missing_field = _sample_payload()
    del missing_field["turns"][0]["slash_reading"]
    validation_err = client.post(
        "/api/v1/materials/generate",
        json=missing_field,
    )
    assert validation_err.status_code == 422
    assert validation_err.json()["code"] == "VALIDATION_ERROR"
    assert any(
        entry["field"] == "turns.0.slash_reading"
        for entry in validation_err.json()["errors"]
    )

    duplicate_order = _sample_payload()
    duplicate_order["turns"][1]["order"] = 1
    domain_err = client.post(
        "/api/v1/materials/generate",
        json=duplicate_order,
    )
    assert domain_err.status_code == 422
    assert domain_err.json()["code"] == "DOMAIN_ERROR"


def test_generate_bundle_maps_audio_errors_cleanly() -> None:
    config_client = _make_client(
        FakeAudioSynthesizer(
            error=AudioConfigurationError("ELEVENLABS_API_KEY is not configured.")
        )
    )
    config_resp = config_client.post(
        "/api/v1/materials/generate",
        json=_sample_payload(),
    )
    assert config_resp.status_code == 503
    assert config_resp.json()["code"] == "AUDIO_CONFIGURATION_ERROR"

    upstream_client = _make_client(
        FakeAudioSynthesizer(error=AudioSynthesisError("ElevenLabs API returned 500"))
    )
    upstream_resp = upstream_client.post(
        "/api/v1/materials/generate",
        json=_sample_payload(),
    )
    assert upstream_resp.status_code == 502
    assert upstream_resp.json()["code"] == "AUDIO_SYNTHESIS_ERROR"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/sessions"),
        ("POST", "/api/v1/sessions"),
        ("GET", "/api/v1/export/progress.csv"),
        ("POST", "/api/v1/export/anki.tsv"),
    ],
)
def test_removed_legacy_api_routes_return_404(method: str, path: str) -> None:
    client = _make_client()
    response = client.request(method, path)
    assert response.status_code == 404


def test_generate_bundle_accepts_tts_text_and_remains_backward_compatible() -> None:
    fake_audio = FakeAudioSynthesizer()
    client = _make_client(fake_audio)

    expressive_payload = _sample_payload()
    expressive_payload["turns"][0]["tts_text"] = (
        "[slightly hesitant] Could we push the demo back to Friday?"
    )
    expressive_resp = client.post(
        "/api/v1/materials/generate",
        json=expressive_payload,
    )
    assert expressive_resp.status_code == 200
    assert (
        fake_audio.calls[0].ordered_turns[0].tts_text
        == "[slightly hesitant] Could we push the demo back to Friday?"
    )
    assert fake_audio.calls[0].ordered_turns[1].tts_text is None

    legacy_resp = client.post(
        "/api/v1/materials/generate",
        json=_sample_payload(),
    )
    assert legacy_resp.status_code == 200
    assert fake_audio.calls[1].ordered_turns[0].tts_text is None


def test_generate_bundle_preserves_curated_exposure_metadata() -> None:
    client = _make_client()
    payload = _sample_payload()
    payload["exposure_metadata"] = {
        "keywords": ["deadline negotiation", "agile"],
        "tags": ["workplace", "hedging"],
        "structures": ["could we + base verb"],
        "vocabulary": ["push the demo back", "lock the scope"],
        "pedagogical_notes": "Introduce gentle pushback in the next step.",
    }

    response = client.post("/api/v1/materials/generate", json=payload)

    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content), mode="r") as archive:
        exposure = json.loads(archive.read(EXPOSURE_JSON_FILENAME))
        assert exposure["metadata_source"] == "llm"
        assert exposure["exposure_status"] == "generated"
        assert exposure["keywords"] == ["deadline negotiation", "agile"]
        assert exposure["structures"] == ["could we + base verb"]
        assert exposure["pedagogical_notes"] == (
            "Introduce gentle pushback in the next step."
        )
