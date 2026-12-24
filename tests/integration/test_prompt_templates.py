"""Integration checks verifying prompt template examples match the session API."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infrastructure.config.settings import Settings
from presentation.dependencies import get_app_settings
from presentation.main import create_app

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]
WEEKLY_PROMPT_PATH = REPO_ROOT / "prompts" / "weekly_session.md"
ANKI_PROMPT_PATH = REPO_ROOT / "prompts" / "anki_cards.md"

_JSON_FENCE_RE = re.compile(r"```json\s*(.*?)\s*```", re.DOTALL)


def _extract_last_json_fence(markdown_path: Path) -> str:
    content = markdown_path.read_text(encoding="utf-8")
    matches = _JSON_FENCE_RE.findall(content)
    assert matches, f"No fenced ```json``` block found in {markdown_path}"
    return matches[-1]


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app()
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        STUDY_DATA_DIR=tmp_path / "study_data",
    )
    app.dependency_overrides[get_app_settings] = lambda: settings
    return TestClient(app)


def test_weekly_session_prompt_example_imports_and_exports_anki(
    tmp_path: Path,
) -> None:
    raw_json = _extract_last_json_fence(WEEKLY_PROMPT_PATH)
    fenced_payload = f"```json\n{raw_json}\n```"
    client = _make_client(tmp_path)

    response = client.post(
        "/api/v1/sessions",
        data={"payload_json": fenced_payload},
    )

    assert response.status_code == 201
    created = response.json()
    session_id = created["session_id"]
    assert session_id
    assert len(created["turns"]) >= 3
    for turn in created["turns"]:
        assert "/" in turn["slash_reading"]
        assert "{{c1::" in turn["cloze_text"]

    assert len(created["anki_candidates"]) >= 1
    for card in created["anki_candidates"]:
        assert "<b>" in card["front_sentence"]
        assert "{{c1::" not in card["front_sentence"]
        assert card["pronunciation_ipa"].startswith("<b>/")
        assert card["pronunciation_ipa"].endswith("/</b>")
        assert "\t" not in card["front_sentence"]
        assert "\n" not in card["usage_explanation"]

    export_resp = client.get(f"/api/v1/export/sessions/{session_id}/anki.tsv")
    assert export_resp.status_code == 200
    lines = export_resp.text.splitlines()
    assert lines[:3] == ["#separator:tab", "#html:true", "#notetype:Basic"]
    assert len(lines[3:]) == len(created["anki_candidates"])
    for line in lines[3:]:
        assert len(line.split("\t")) == 2


def test_anki_cards_prompt_example_exports_basic_html_tsv(tmp_path: Path) -> None:
    anki_cards: list[dict[str, Any]] = json.loads(
        _extract_last_json_fence(ANKI_PROMPT_PATH)
    )
    assert len(anki_cards) >= 1
    assert any(card["synonyms"] == "" for card in anki_cards)
    for card in anki_cards:
        assert "<b>" in card["front_sentence"]
        assert "{{c1::" not in card["front_sentence"]
        assert card["pronunciation_ipa"].startswith("<b>/")
        assert card["pronunciation_ipa"].endswith("/</b>")
        for key in (
            "front_sentence",
            "target_chunk",
            "pronunciation_ipa",
            "synonyms",
            "usage_explanation",
        ):
            assert "\t" not in card[key]
            assert "\n" not in card[key]
        assert "audio_turn_order" not in card

    client = _make_client(tmp_path)
    export_response = client.post("/api/v1/export/anki.tsv", json=anki_cards)
    assert export_response.status_code == 200
    lines = export_response.text.splitlines()
    assert lines[:3] == ["#separator:tab", "#html:true", "#notetype:Basic"]
    assert len(lines[3:]) == len(anki_cards)
    for line in lines[3:]:
        assert len(line.split("\t")) == 2
