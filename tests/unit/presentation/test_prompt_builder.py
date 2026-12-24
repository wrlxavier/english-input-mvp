from pathlib import Path

import pytest

from presentation.prompt_templates import (
    extract_prompt_text_block,
    load_prompt_templates,
)

pytestmark = pytest.mark.unit


def test_load_prompt_templates_reads_repo_templates() -> None:
    loaded = load_prompt_templates()

    assert "{{SESSION_ID}}" not in loaded.weekly_session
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
