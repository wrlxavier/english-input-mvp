from pathlib import Path

import pytest

from presentation.prompt_templates import (
    build_study_material_prompt,
    extract_prompt_text_block,
    format_speaker_slots,
    load_study_material_template,
)

pytestmark = pytest.mark.unit


def test_load_study_material_template_reads_repo_template() -> None:
    template = load_study_material_template()

    for placeholder in (
        "{{TARGET_TOPIC}}",
        "{{TARGET_LEVEL}}",
        "{{SPEAKER_COUNT}}",
        "{{TURN_COUNT}}",
        "{{NOTICING_FOCUS}}",
        "{{SPEAKER_SLOTS}}",
        "{{EXTRA_INSTRUCTIONS}}",
    ):
        assert placeholder in template

    assert "voice_slot_A" in template
    assert "voice_slot_B" in template
    assert "anki_candidates" not in template or "Do NOT include" in template
    assert "{{PROGRESS_CSV_ROWS}}" not in template


def test_format_speaker_slots_supports_monologue_dialogue_and_group() -> None:
    assert "monologue" in format_speaker_slots(1)
    assert "voice_slot_A" in format_speaker_slots(1)
    assert "voice_slot_B" not in format_speaker_slots(1)

    dialogue = format_speaker_slots(2)
    assert "voice_slot_A" in dialogue
    assert "voice_slot_B" in dialogue

    group = format_speaker_slots(3)
    assert "3 speakers" in group
    assert "voice_slot_A" in group
    assert "voice_slot_B" in group

    with pytest.raises(ValueError, match="positive integer"):
        format_speaker_slots(0)


def test_build_study_material_prompt_interpolates_all_placeholders() -> None:
    prompt = build_study_material_prompt(
        topic="Negotiating deadlines",
        target_level="B2",
        speakers_count=1,
        turns_count=6,
        noticing_focus="Hedging expressions",
        extra_instructions="Keep turns concise.",
    )

    assert "- target_topic: Negotiating deadlines" in prompt
    assert "- target_level: B2" in prompt
    assert "- speakers_count: 1" in prompt
    assert "- desired_turn_count: 6" in prompt
    assert "- noticing_focus: Hedging expressions" in prompt
    assert "- extra_instructions: Keep turns concise." in prompt
    for placeholder in (
        "{{TARGET_TOPIC}}",
        "{{TARGET_LEVEL}}",
        "{{SPEAKER_COUNT}}",
        "{{TURN_COUNT}}",
        "{{NOTICING_FOCUS}}",
        "{{SPEAKER_SLOTS}}",
        "{{EXTRA_INSTRUCTIONS}}",
    ):
        assert placeholder not in prompt


def test_build_study_material_prompt_validates_inputs() -> None:
    with pytest.raises(ValueError, match="topic"):
        build_study_material_prompt(topic="   ")

    with pytest.raises(ValueError, match="target_level"):
        build_study_material_prompt(topic="Travel", target_level="  ")

    with pytest.raises(ValueError, match="turns_count"):
        build_study_material_prompt(topic="Travel", turns_count=0)


def test_extract_prompt_text_block_raises_when_missing(tmp_path: Path) -> None:
    path = tmp_path / "empty.md"
    path.write_text("# No text fence here\n```json\n{}\n```\n", encoding="utf-8")

    with pytest.raises(ValueError, match="No fenced ```text``` block"):
        extract_prompt_text_block(path)
