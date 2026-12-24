import pytest

from domain import DialogueTurn, InvalidStudyMaterialError, StudyMaterial

pytestmark = pytest.mark.unit


def _make_turn(
    order: int = 1,
    *,
    speaker: str = "Maya",
    text: str = "Could we push the demo back to Friday?",
    slash_reading: str = "Could we push / the demo back to Friday?",
    cloze_text: str = "Could we {{c1::push the demo back}} to Friday?",
    tone_emotion: str | None = "collaborative",
    pace: str | None = "natural",
    voice_profile: str | None = "voice_slot_A",
    tts_text: str | None = None,
) -> DialogueTurn:
    return DialogueTurn(
        order=order,
        speaker=speaker,
        text=text,
        slash_reading=slash_reading,
        cloze_text=cloze_text,
        tone_emotion=tone_emotion,
        pace=pace,
        voice_profile=voice_profile,
        tts_text=tts_text,
    )


def test_dialogue_turn_trims_required_and_normalizes_optional_fields() -> None:
    turn = _make_turn(
        speaker="  Maya  ",
        text="  Hello there.  ",
        slash_reading="  Hello / there.  ",
        cloze_text="  {{c1::Hello}} there.  ",
        tone_emotion="   ",
        pace="",
        voice_profile="  voice_slot_A  ",
        tts_text="   ",
    )

    assert turn.speaker == "Maya"
    assert turn.text == "Hello there."
    assert turn.slash_reading == "Hello / there."
    assert turn.cloze_text == "{{c1::Hello}} there."
    assert turn.tone_emotion is None
    assert turn.pace is None
    assert turn.voice_profile == "voice_slot_A"
    assert turn.tts_text is None
    assert turn.audio_text == "Hello there."


def test_dialogue_turn_prefers_tts_text_for_audio_text() -> None:
    turn = _make_turn(
        text="Hello there.",
        tts_text="  [warmly] Hello there.  ",
    )

    assert turn.tts_text == "[warmly] Hello there."
    assert turn.audio_text == "[warmly] Hello there."


@pytest.mark.parametrize("bad_order", [0, -1, True])
def test_dialogue_turn_rejects_invalid_order(bad_order: int) -> None:
    with pytest.raises(InvalidStudyMaterialError, match="turn order"):
        _make_turn(order=bad_order)


@pytest.mark.parametrize(
    "field_name",
    ["speaker", "text", "slash_reading", "cloze_text"],
)
def test_dialogue_turn_rejects_blank_required_fields(field_name: str) -> None:
    with pytest.raises(InvalidStudyMaterialError, match=field_name):
        _make_turn(**{field_name: "   "})


def test_study_material_normalizes_fields_and_orders_turns() -> None:
    turn_two = _make_turn(order=2, speaker="Liam", voice_profile="voice_slot_B")
    turn_one = _make_turn(order=1, speaker="Maya", voice_profile="voice_slot_A")

    material = StudyMaterial(
        topic="  Negotiating deadlines  ",
        target_level="  B2  ",
        noticing_focus="   ",
        turns=(turn_two, turn_one),
    )

    assert material.topic == "Negotiating deadlines"
    assert material.target_level == "B2"
    assert material.noticing_focus is None
    assert [turn.order for turn in material.ordered_turns] == [1, 2]


def test_study_material_supports_optional_noticing_focus() -> None:
    material = StudyMaterial(
        topic="Daily habits",
        target_level="B1",
        noticing_focus="  Contractions and weak forms  ",
        turns=(_make_turn(order=1, speaker="Narrator"),),
    )

    assert material.noticing_focus == "Contractions and weak forms"


def test_study_material_rejects_empty_topic_level_turns_and_duplicate_order() -> None:
    turn = _make_turn(order=1)

    with pytest.raises(InvalidStudyMaterialError, match="topic"):
        StudyMaterial(topic="  ", target_level="B2", turns=(turn,))

    with pytest.raises(InvalidStudyMaterialError, match="target_level"):
        StudyMaterial(topic="Topic", target_level="  ", turns=(turn,))

    with pytest.raises(InvalidStudyMaterialError, match="at least one DialogueTurn"):
        StudyMaterial(topic="Topic", target_level="B2", turns=())

    with pytest.raises(
        InvalidStudyMaterialError, match="Duplicate dialogue turn order"
    ):
        StudyMaterial(
            topic="Topic", target_level="B2", turns=(turn, _make_turn(order=1))
        )
