"""Integration checks verifying prompt template examples match the bundle API."""

import io
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from application import (
    AUDIO_FILENAME,
    CLOZE_PDF_FILENAME,
    FULL_TEXT_PDF_FILENAME,
)
from domain import StudyMaterial
from presentation.dependencies import get_audio_synthesizer
from presentation.main import create_app

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDY_MATERIAL_PROMPT_PATH = REPO_ROOT / "prompts" / "study_material.md"

_JSON_FENCE_RE = re.compile(r"```json\s*(.*?)\s*```", re.DOTALL)


class FakeAudioSynthesizer:
    def synthesize(self, material: StudyMaterial) -> bytes:
        return f"MP3:{len(material.turns)}".encode()


def _extract_last_json_fence(markdown_path: Path) -> str:
    content = markdown_path.read_text(encoding="utf-8")
    matches = _JSON_FENCE_RE.findall(content)
    assert matches, f"No fenced ```json``` block found in {markdown_path}"
    return matches[-1]


def test_study_material_prompt_example_generates_valid_zip_bundle() -> None:
    raw_json = _extract_last_json_fence(STUDY_MATERIAL_PROMPT_PATH)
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
        ]
        assert archive.read(AUDIO_FILENAME) == b"MP3:3"
        assert archive.read(CLOZE_PDF_FILENAME).startswith(b"%PDF-")
        assert archive.read(FULL_TEXT_PDF_FILENAME).startswith(b"%PDF-")
