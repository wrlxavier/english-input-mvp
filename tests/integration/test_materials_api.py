"""Integration tests for the stateless material bundle generation API."""

import io
import json
import zipfile
from typing import Any

import pytest
from fastapi.testclient import TestClient

from application import (
    AUDIO_FILENAME,
    CLOZE_PDF_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    AudioConfigurationError,
    AudioSynthesisError,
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
        error: Exception | None = None,
    ) -> None:
        self._payload = payload
        self._error = error
        self.calls: list[StudyMaterial] = []

    def synthesize(self, material: StudyMaterial) -> bytes:
        self.calls.append(material)
        if self._error is not None:
            raise self._error
        return self._payload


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
                "voice_profile": "voice_slot_A",
            },
            {
                "order": 2,
                "speaker": "Liam",
                "tone_emotion": "calm",
                "pace": "natural",
                "text": "That works for me, as long as we lock the scope.",
                "slash_reading": "That works for me, / as long as we lock the scope.",
                "cloze_text": (
                    "That works for me, {{c1::as long as}} we lock the scope."
                ),
                "voice_profile": "voice_slot_B",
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


def test_generate_bundle_accepts_fenced_form_payload_and_returns_zip() -> None:
    fake_audio = FakeAudioSynthesizer(payload=b"ID3-dialogue")
    client = _make_client(fake_audio)
    fenced = f"```json\n{json.dumps(_sample_payload(), indent=2)}\n```"

    response = client.post(
        "/api/v1/materials/generate",
        data={"payload_json": fenced},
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
        ]
        assert archive.read(AUDIO_FILENAME) == b"ID3-dialogue"
        assert archive.read(CLOZE_PDF_FILENAME).startswith(b"%PDF-")
        assert archive.read(FULL_TEXT_PDF_FILENAME).startswith(b"%PDF-")


def test_generate_bundle_accepts_json_wrapper_and_direct_json_object() -> None:
    client = _make_client()
    raw_payload = _sample_payload()

    wrapper_resp = client.post(
        "/api/v1/materials/generate",
        json={"payload_json": f"```json\n{json.dumps(raw_payload)}\n```"},
    )
    direct_resp = client.post(
        "/api/v1/materials/generate",
        json=raw_payload,
    )

    assert wrapper_resp.status_code == 200
    assert direct_resp.status_code == 200
    for resp in (wrapper_resp, direct_resp):
        with zipfile.ZipFile(io.BytesIO(resp.content), mode="r") as archive:
            assert archive.namelist() == [
                AUDIO_FILENAME,
                CLOZE_PDF_FILENAME,
                FULL_TEXT_PDF_FILENAME,
            ]


def test_generate_bundle_rejects_malformed_and_invalid_payloads() -> None:
    client = _make_client()

    bad_json = client.post(
        "/api/v1/materials/generate",
        data={"payload_json": "{not-valid-json"},
    )
    assert bad_json.status_code == 400
    assert bad_json.json()["code"] == "INVALID_JSON"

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
