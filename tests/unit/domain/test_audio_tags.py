import pytest

from domain import contains_audio_tags, strip_audio_tags

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("[whispers] Come closer.", "Come closer."),
        ("That's hilarious. [laughs]", "That's hilarious."),
        ("I mean, [chuckles] we're close.", "I mean, we're close."),
        (
            "[whispering, tense] Look, between you and me... [sighs] we can't wait.",
            "Look, between you and me... we can't wait.",
        ),
        (
            "[starting calm, then losing patience] Stop interrupting me!",
            "Stop interrupting me!",
        ),
        ("[whispers] [sad] Oh no.", "Oh no."),
        ("Wait [gasps], really?", "Wait, really?"),
        ("Really [sighs].", "Really."),
        ("Oh [laughs]! That's awesome.", "Oh! That's awesome."),
        ("Is it [hesitates] ?", "Is it?"),
        ("Wait [pause]... okay.", "Wait... okay."),
        ("Wait[sighs]there.", "Wait there."),
        ("He said ([laughs] quietly) okay.", "He said (quietly) okay."),
        ("[whispering [quietly]] Stay back.", "Stay back."),
        ("[2-second pause] Now listen.", "Now listen."),
        ("[sighs]\nNext line.", "Next line."),
        ("First line [sighs]\nSecond line.", "First line\nSecond line."),
        ("[sighs]   [rushed]", ""),
    ],
)
def test_strip_audio_tags_cleans_tags_and_normalizes_spacing(
    raw: str,
    expected: str,
) -> None:
    assert strip_audio_tags(raw) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Plain spoken English with no tags.",
        "Could we {{c1::push the demo back::phrasal verb}} to Friday?",
        "Could we push / the demo back to Friday?",
        "Fill in ____________ here.",
        "See note [1] and section [2026].",
        "Wait ... really?",
        "Empty brackets [] stay untouched.",
        "Omitted text [...] stays untouched.",
    ],
)
def test_strip_audio_tags_preserves_non_tag_text_verbatim(text: str) -> None:
    assert strip_audio_tags(text) == text
    assert contains_audio_tags(text) is False


def test_contains_audio_tags_detects_inline_cues() -> None:
    assert contains_audio_tags("[sighs] Long day.") is True
    assert contains_audio_tags("Wait [whispering, tense] right here.") is True
    assert contains_audio_tags("Reference [2] only.") is False
