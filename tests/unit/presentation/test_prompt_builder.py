from datetime import UTC, datetime
from pathlib import Path

import pytest

from presentation.prompt_templates import (
    extract_prompt_text_block,
    load_prompt_templates,
    suggest_session_id,
)

pytestmark = pytest.mark.unit


def test_load_prompt_templates_reads_repo_templates() -> None:
    loaded = load_prompt_templates()

    assert "{{SESSION_ID}}" in loaded.weekly_session
    assert "{{TARGET_TOPIC}}" in loaded.weekly_session
    assert "{{PROGRESS_CSV_ROWS}}" in loaded.weekly_session
    assert "voice_slot_A" in loaded.weekly_session
    assert "{{TARGET_CHUNKS}}" in loaded.anki_cards
    assert "{{CONTEXT_TOPIC}}" in loaded.anki_cards


def test_extract_prompt_text_block_raises_when_missing(tmp_path: Path) -> None:
    path = tmp_path / "empty.md"
    path.write_text("# No text fence here\n```json\n{}\n```\n", encoding="utf-8")

    with pytest.raises(ValueError, match="No fenced ```text``` block"):
        extract_prompt_text_block(path)


def test_suggest_session_id_formats_iso_week_and_day() -> None:
    suggested = suggest_session_id(datetime(2026, 12, 23, 12, 0, tzinfo=UTC))
    assert suggested == "2026-W52-D03"
