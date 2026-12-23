from presentation.formatting import (
    ClozeSegment,
    extract_cloze_answers,
    parse_cloze_segments,
    split_slash_chunks,
)


def test_parse_cloze_segments_extracts_blanks_and_hints() -> None:
    text = (
        "Could we {{c1::push the demo back}} to Friday "
        "so we {{c2::polish::improve}} it?"
    )

    segments = parse_cloze_segments(text)

    assert segments == (
        ClozeSegment(kind="text", value="Could we "),
        ClozeSegment(
            kind="blank",
            value="push the demo back",
            hint=None,
            index=0,
            width=20,
        ),
        ClozeSegment(kind="text", value=" to Friday so we "),
        ClozeSegment(
            kind="blank",
            value="polish",
            hint="improve",
            index=1,
            width=8,
        ),
        ClozeSegment(kind="text", value=" it?"),
    )
    assert extract_cloze_answers(text) == ("push the demo back", "polish")


def test_parse_cloze_segments_handles_plain_text_without_markers() -> None:
    segments = parse_cloze_segments("No blanks in this sentence.")

    assert segments == (ClozeSegment(kind="text", value="No blanks in this sentence."),)
    assert extract_cloze_answers("No blanks in this sentence.") == ()


def test_parse_cloze_segments_clamps_blank_width() -> None:
    long_answer = "a very long target phrase spanning well beyond thirty chars"
    segments = parse_cloze_segments(f"Say {{{{c1::{long_answer}}}}}.")

    assert segments[1].kind == "blank"
    assert segments[1].width == 28


def test_split_slash_chunks_trims_and_ignores_empty_segments() -> None:
    chunks = split_slash_chunks("Could we push / the demo back / / to Friday?")

    assert chunks == ("Could we push", "the demo back", "to Friday?")
