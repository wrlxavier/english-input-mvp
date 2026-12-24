from pathlib import Path

import pytest

from presentation.parsing import parse_json_array
from presentation.prompt_templates import (
    build_anki_cards_prompt,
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
    assert "anki_candidates" in loaded.weekly_session
    assert "front_sentence" in loaded.weekly_session
    assert "pronunciation_ipa" in loaded.weekly_session
    assert "usage_explanation" in loaded.weekly_session
    assert "cloze_sentence" not in loaded.weekly_session
    assert "contextual_meaning" not in loaded.weekly_session

    assert "{{TARGET_LEVEL}}" in loaded.anki_cards
    assert "{{CONTEXT_TOPIC}}" in loaded.anki_cards
    assert "{{TARGET_CHUNKS}}" in loaded.anki_cards
    assert "MONOLINGUAL ONLY" in loaded.anki_cards
    assert "front_sentence" in loaded.anki_cards
    assert "pronunciation_ipa" in loaded.anki_cards
    assert "synonyms" in loaded.anki_cards
    assert "usage_explanation" in loaded.anki_cards
    assert "cloze_sentence" not in loaded.anki_cards
    assert "contextual_meaning" not in loaded.anki_cards
    assert "MONOLINGUAL ONLY" in loaded.weekly_session


def test_build_anki_cards_prompt_interpolates_inputs() -> None:
    prompt = build_anki_cards_prompt(
        target_level="B2",
        context_topic="Remote engineering standups",
        target_chunks=["hold off on", "as long as"],
    )

    assert "- target_level: B2" in prompt
    assert "- context_topic: Remote engineering standups" in prompt
    assert "- hold off on\n- as long as" in prompt
    assert "{{TARGET_LEVEL}}" not in prompt
    assert "{{CONTEXT_TOPIC}}" not in prompt
    assert "{{TARGET_CHUNKS}}" not in prompt

    with pytest.raises(ValueError, match="target_level"):
        build_anki_cards_prompt(
            target_level="   ",
            context_topic="Standups",
            target_chunks=["hold off on"],
        )

    with pytest.raises(ValueError, match="target_chunks"):
        build_anki_cards_prompt(
            target_level="B2",
            context_topic="Standups",
            target_chunks=["   "],
        )


def test_parse_json_array_strips_fences_and_validates() -> None:
    parsed = parse_json_array('```json\n[{"front_sentence": "Hi"}]\n```')
    assert parsed == [{"front_sentence": "Hi"}]

    with pytest.raises(ValueError, match="must not be empty"):
        parse_json_array("   ")

    with pytest.raises(ValueError, match="top-level array"):
        parse_json_array('{"not": "an array"}')

    with pytest.raises(ValueError, match="Malformed JSON"):
        parse_json_array("[invalid")


def test_extract_prompt_text_block_raises_when_missing(tmp_path: Path) -> None:
    path = tmp_path / "empty.md"
    path.write_text("# No text fence here\n```json\n{}\n```\n", encoding="utf-8")

    with pytest.raises(ValueError, match="No fenced ```text``` block"):
        extract_prompt_text_block(path)
