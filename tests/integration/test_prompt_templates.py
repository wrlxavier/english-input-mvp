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


def test_weekly_session_prompt_example_imports_cleanly(tmp_path: Path) -> None:
    raw_json = _extract_last_json_fence(WEEKLY_PROMPT_PATH)
    fenced_payload = f"```json\n{raw_json}\n```"
    client = _make_client(tmp_path)

    response = client.post(
        "/api/v1/sessions",
        data={"payload_json": fenced_payload},
    )

    assert response.status_code == 201
    created = response.json()
    assert created["session_id"] == "2026-W53-D01"
    assert len(created["turns"]) >= 3
    assert len(created["anki_candidates"]) >= 3
    for turn in created["turns"]:
        assert "/" in turn["slash_reading"]
        assert "{{c1::" in turn["cloze_text"]


def test_anki_cards_prompt_example_imports_and_exports_tsv(tmp_path: Path) -> None:
    session_payload: dict[str, Any] = json.loads(
        _extract_last_json_fence(WEEKLY_PROMPT_PATH)
    )
    anki_candidates: list[dict[str, Any]] = json.loads(
        _extract_last_json_fence(ANKI_PROMPT_PATH)
    )
    assert len(anki_candidates) >= 1
    for card in anki_candidates:
        assert "{{c1::" in card["cloze_sentence"]
        assert "\t" not in card["cloze_sentence"]
        assert "\t" not in card["target_chunk"]
        assert "\t" not in card["contextual_meaning"]

    session_payload["session_id"] = "2026-W53-D02"
    session_payload["anki_candidates"] = anki_candidates
    client = _make_client(tmp_path)

    create_response = client.post(
        "/api/v1/sessions",
        data={"payload_json": json.dumps(session_payload)},
    )
    assert create_response.status_code == 201

    export_response = client.get("/api/v1/export/sessions/2026-W53-D02/anki.tsv")
    assert export_response.status_code == 200
    lines = export_response.text.strip().splitlines()
    assert len(lines) == len(anki_candidates)
    for line in lines:
        assert len(line.split("\t")) == 4
