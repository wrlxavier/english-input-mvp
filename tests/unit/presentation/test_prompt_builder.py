from pathlib import Path

import pytest

from presentation.prompt_templates import (
    VOICE_SLOT_DESCRIPTIONS,
    build_study_material_prompt,
    extract_prompt_text_block,
    format_speaker_slots,
    load_study_material_template,
)

pytestmark = pytest.mark.unit


def test_load_study_material_template_reads_four_voice_profiles() -> None:
    template = load_study_material_template()

    for placeholder in (
        "{{TARGET_TOPIC}}",
        "{{TARGET_LEVEL}}",
        "{{SPEAKER_COUNT}}",
        "{{TURN_COUNT}}",
        "{{NOTICING_FOCUS}}",
        "{{SPEAKER_SLOTS}}",
        "{{AUDIO_DIRECTION}}",
        "{{HISTORY_GUIDANCE}}",
        "{{EXTRA_INSTRUCTIONS}}",
    ):
        assert placeholder in template

    for slot in ("voice_slot_A", "voice_slot_B", "voice_slot_C", "voice_slot_D"):
        assert slot in template
    assert "aged 20" in template
    assert "mature adult" in template
    assert "anki_candidates" not in template or "Do NOT include" in template


def test_format_speaker_slots_supports_one_to_four_speakers_with_profiles() -> None:
    monologue = format_speaker_slots(1)
    assert "monologue" in monologue
    for description in VOICE_SLOT_DESCRIPTIONS:
        assert description in monologue

    dialogue = format_speaker_slots(2)
    assert "2 speakers" in dialogue
    assert "exactly 2 distinct" in dialogue

    group = format_speaker_slots(4)
    assert "4 speakers" in group
    assert "exactly 4 distinct" in group

    for invalid_count in (0, -1, 5):
        with pytest.raises(ValueError, match="between 1 and 4"):
            format_speaker_slots(invalid_count)


def test_build_study_material_prompt_interpolates_all_placeholders() -> None:
    prompt = build_study_material_prompt(
        topic="Negotiating deadlines",
        target_level="B2",
        speakers_count=3,
        turns_count=6,
        noticing_focus="Hedging expressions",
        extra_instructions="Keep turns concise.",
    )

    assert "- target_topic: Negotiating deadlines" in prompt
    assert "- target_level: B2" in prompt
    assert "- speakers_count: 3" in prompt
    assert "- desired_turn_count: 6" in prompt
    assert "- noticing_focus: Hedging expressions" in prompt
    assert "- extra_instructions: Keep turns concise." in prompt
    assert "choose exactly 3 distinct voice slots" in prompt

    for placeholder in (
        "{{TARGET_TOPIC}}",
        "{{TARGET_LEVEL}}",
        "{{SPEAKER_COUNT}}",
        "{{TURN_COUNT}}",
        "{{NOTICING_FOCUS}}",
        "{{SPEAKER_SLOTS}}",
        "{{AUDIO_DIRECTION}}",
        "{{HISTORY_GUIDANCE}}",
        "{{EXTRA_INSTRUCTIONS}}",
    ):
        assert placeholder not in prompt

    assert "Learner Exposure History" not in prompt
    assert "exposure_history.md" not in prompt

    assert "tts_text" in prompt
    assert "[whispers]" in prompt
    assert "[sighs]" in prompt
    assert "NEVER use SSML" in prompt
    assert "NEVER put spoken words inside brackets" in prompt
    assert "typically 1–2 natural cues per turn" in prompt


def test_build_study_material_prompt_supports_disabling_audio_tags() -> None:
    prompt = build_study_material_prompt(
        topic="Daily routine",
        expressive_audio=False,
    )

    assert "Disabled" in prompt
    assert "Do NOT include any square-bracket" in prompt
    assert "[whispers] Come closer." not in prompt


def test_build_study_material_prompt_includes_i_plus_one_history_when_enabled() -> None:
    without_history = build_study_material_prompt(
        topic="Daily routine",
        use_exposure_history=False,
    )
    with_history = build_study_material_prompt(
        topic="Daily routine",
        use_exposure_history=True,
    )

    assert "Learner Exposure History" not in without_history
    assert "exposure_history.md" not in without_history

    assert "### Learner Exposure History (i + 1 Principle)" in with_history
    assert "exposure_history.md" in with_history
    assert "exposure" in with_history
    assert (
        "do **not** assume all listed structures or vocabulary have been mastered"
        in with_history
    )
    assert "avoiding literal repetition" in with_history
    assert "small, controlled increase in difficulty" in with_history


def test_build_study_material_prompt_validates_inputs() -> None:
    with pytest.raises(ValueError, match="topic"):
        build_study_material_prompt(topic="   ")

    with pytest.raises(ValueError, match="target_level"):
        build_study_material_prompt(topic="Travel", target_level="  ")

    with pytest.raises(ValueError, match="between 1 and 4"):
        build_study_material_prompt(topic="Travel", speakers_count=5)

    with pytest.raises(ValueError, match="turns_count"):
        build_study_material_prompt(topic="Travel", turns_count=0)


def test_extract_prompt_text_block_raises_when_missing(tmp_path: Path) -> None:
    path = tmp_path / "empty.md"
    path.write_text("# No text fence here\n```json\n{}\n```\n", encoding="utf-8")

    with pytest.raises(ValueError, match="No fenced ```text``` block"):
        extract_prompt_text_block(path)
