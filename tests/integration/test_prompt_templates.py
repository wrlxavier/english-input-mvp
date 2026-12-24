"""Integration checks verifying prompt template examples match the bundle API."""

import io
import json
import re
import zipfile
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from application import (
    AUDIO_FILENAME,
    AUDIO_PARTS_DIR,
    CLOZE_PDF_FILENAME,
    EXPOSURE_JSON_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    MATERIAL_JSON_FILENAME,
    SynthesizedAudio,
)
from domain import StudyMaterial, contains_audio_tags
from presentation.dependencies import get_audio_synthesizer
from presentation.main import create_app

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDY_MATERIAL_PROMPT_PATH = REPO_ROOT / "prompts" / "study_material.md"

_JSON_FENCE_RE = re.compile(r"```json\s*(.*?)\s*```", re.DOTALL)
_PDF_STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    chunks: list[str] = []
    for match in _PDF_STREAM_RE.finditer(pdf_bytes):
        try:
            chunks.append(zlib.decompress(match.group(1)).decode("latin-1", "replace"))
        except zlib.error:
            continue
    return "\n".join(chunks)


class FakeAudioSynthesizer:
    def synthesize(self, material: StudyMaterial) -> SynthesizedAudio:
        return SynthesizedAudio(
            merged_mp3=f"MP3:{len(material.turns)}".encode(),
            turn_clips=tuple(
                (f"turn_{turn.order:02d}.mp3", f"PART:{turn.order}".encode())
                for turn in material.ordered_turns
            ),
        )


def _extract_last_json_fence(markdown_path: Path) -> str:
    content = markdown_path.read_text(encoding="utf-8")
    matches = _JSON_FENCE_RE.findall(content)
    assert matches, f"No fenced ```json``` block found in {markdown_path}"
    return matches[-1]


def test_study_material_prompt_example_generates_valid_zip_bundle() -> None:
    raw_json = _extract_last_json_fence(STUDY_MATERIAL_PROMPT_PATH)
    example_data = json.loads(raw_json)
    allowed_slots = {"voice_slot_A", "voice_slot_B", "voice_slot_C", "voice_slot_D"}
    for turn in example_data["turns"]:
        assert turn["voice_profile"] in allowed_slots
        assert contains_audio_tags(turn["tts_text"]) is True
        assert contains_audio_tags(turn["text"]) is False
        assert contains_audio_tags(turn["slash_reading"]) is False
        assert contains_audio_tags(turn["cloze_text"]) is False

    fenced_payload = f"```json\n{raw_json}\n```"
    app = create_app()
    app.dependency_overrides[get_audio_synthesizer] = lambda: FakeAudioSynthesizer()
    client = TestClient(app)

    response = client.post(
        "/api/v1/materials/generate",
        data={"payload_json": fenced_payload},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.content), mode="r") as archive:
        assert archive.namelist() == [
            AUDIO_FILENAME,
            CLOZE_PDF_FILENAME,
            FULL_TEXT_PDF_FILENAME,
            MATERIAL_JSON_FILENAME,
            EXPOSURE_JSON_FILENAME,
            f"{AUDIO_PARTS_DIR}/turn_01.mp3",
            f"{AUDIO_PARTS_DIR}/turn_02.mp3",
            f"{AUDIO_PARTS_DIR}/turn_03.mp3",
        ]
        assert archive.read(AUDIO_FILENAME) == b"MP3:3"
        cloze_pdf = archive.read(CLOZE_PDF_FILENAME)
        full_pdf = archive.read(FULL_TEXT_PDF_FILENAME)
        assert cloze_pdf.startswith(b"%PDF-")
        assert full_pdf.startswith(b"%PDF-")
        for pdf_text in (_extract_pdf_text(cloze_pdf), _extract_pdf_text(full_pdf)):
            assert "[slightly hesitant]" not in pdf_text
            assert "[sighs]" not in pdf_text
            assert "[calm, reassuring]" not in pdf_text
            assert "[relieved, slight chuckle]" not in pdf_text
        assert json.loads(archive.read(MATERIAL_JSON_FILENAME)) == example_data
        exposure_data = json.loads(archive.read(EXPOSURE_JSON_FILENAME))
        assert exposure_data["metadata_source"] == "llm"
        assert exposure_data["exposure_status"] == "generated"
        assert exposure_data["keywords"] == ["deadline negotiation", "sprint review"]
        assert archive.read(f"{AUDIO_PARTS_DIR}/turn_01.mp3") == b"PART:1"
