import re
import zlib

import pytest

from domain import DialogueTurn, StudyMaterial
from infrastructure.pdf import (
    FpdfStudyPdfRenderer,
    format_cloze_for_pdf,
    format_slash_reading_for_pdf,
    sanitize_pdf_text,
)

pytestmark = pytest.mark.unit

_STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decompress FlateDecode content streams to inspect rendered PDF text."""
    chunks: list[str] = []
    for match in _STREAM_RE.finditer(pdf_bytes):
        raw_stream = match.group(1)
        try:
            decompressed = zlib.decompress(raw_stream)
        except zlib.error:
            continue
        chunks.append(decompressed.decode("latin-1", errors="replace"))
    return "\n".join(chunks)


def _sample_material() -> StudyMaterial:
    return StudyMaterial(
        topic="Negotiating deadlines — sprint review",
        target_level="B2",
        noticing_focus="Hedging expressions and conditional boundaries",
        turns=(
            DialogueTurn(
                order=2,
                speaker="Liam",
                text="That works for me, as long as we lock the scope.",
                slash_reading="That works for me,/as long as we lock the scope.",
                cloze_text=(
                    "That works for me, {{c1::as long as}} we {{c1::lock the scope}}."
                ),
                tone_emotion="calm and collaborative",
                pace="natural",
                voice_profile="voice_slot_B",
            ),
            DialogueTurn(
                order=1,
                speaker="Maya",
                text="Could we push the demo back to Friday?",
                slash_reading="Could we push / the demo back to Friday?",
                cloze_text=(
                    "Could we {{c1::push the demo back::phrasal verb}} to Friday?"
                ),
                tone_emotion="slightly hesitant",
                pace="natural",
                voice_profile="voice_slot_A",
            ),
        ),
    )


def test_format_helpers_and_unicode_sanitization() -> None:
    cloze = format_cloze_for_pdf(
        "Could we {{c1::push the demo back::phrasal verb}} to {{c1::Friday}}?"
    )
    assert "____________" in cloze
    assert "(phrasal verb)" in cloze
    assert "{{c1::" not in cloze
    assert "push the demo back" not in cloze

    assert format_slash_reading_for_pdf("a/b /  c") == "a / b / c"
    assert sanitize_pdf_text("It’s “great” — really…") == 'It\'s "great" - really...'


def test_renderer_produces_valid_cloze_and_slash_reading_pdfs() -> None:
    renderer = FpdfStudyPdfRenderer()
    rendered = renderer.render(_sample_material())

    assert rendered.cloze_pdf.startswith(b"%PDF-")
    assert rendered.full_text_pdf.startswith(b"%PDF-")

    cloze_content = _extract_pdf_text(rendered.cloze_pdf)
    assert "Negotiating deadlines - sprint review" in cloze_content
    assert "B2" in cloze_content
    assert "Hedging expressions and conditional boundaries" in cloze_content
    assert "Maya" in cloze_content
    assert "slightly hesitant" in cloze_content
    assert "Liam" in cloze_content
    assert "____________" in cloze_content
    assert "phrasal verb" in cloze_content
    # Answers inside cloze markers must not leak into the dictation worksheet
    assert "push the demo back" not in cloze_content
    assert "lock the scope" not in cloze_content
    assert cloze_content.index("Maya") < cloze_content.index("Liam")

    full_content = _extract_pdf_text(rendered.full_text_pdf)
    assert "Negotiating deadlines - sprint review" in full_content
    assert "B2" in full_content
    assert "Hedging expressions and conditional boundaries" in full_content
    assert "Could we push / the demo back to Friday?" in full_content
    assert "That works for me, / as long as we lock the scope." in full_content
    assert full_content.index("Maya") < full_content.index("Liam")


def test_renderer_handles_material_without_optional_fields() -> None:
    material = StudyMaterial(
        topic="Quick monologue",
        target_level="B1",
        noticing_focus=None,
        turns=(
            DialogueTurn(
                order=1,
                speaker="Narrator",
                text="Practice every day.",
                slash_reading="Practice / every day.",
                cloze_text="{{c1::Practice}} every day.",
                tone_emotion=None,
                pace=None,
                voice_profile=None,
            ),
        ),
    )

    rendered = FpdfStudyPdfRenderer().render(material)
    assert rendered.cloze_pdf.startswith(b"%PDF-")
    assert rendered.full_text_pdf.startswith(b"%PDF-")
    cloze_content = _extract_pdf_text(rendered.cloze_pdf)
    assert "NOTICING FOCUS" not in cloze_content
    assert "Narrator" in cloze_content


def test_renderer_strips_leaked_audio_tags_from_all_pdf_fields() -> None:
    material = StudyMaterial(
        topic="[excited] Negotiating deadlines [1]",
        target_level="B2",
        noticing_focus="[thoughtful] Hedging expressions",
        turns=(
            DialogueTurn(
                order=1,
                speaker="[calm] Maya",
                text="Come closer, we need to talk.",
                tts_text="[whispering, tense] Come closer... [sighs] we need to talk.",
                slash_reading=(
                    "[whispering, tense] Come closer / [sighs] / we need to talk."
                ),
                cloze_text=(
                    "[whispers] {{c1::[rushed] push back::[calm] phrasal verb}} "
                    "to [laughs] Friday?"
                ),
                tone_emotion="[sighs] hesitant",
                pace="[slowly] natural",
                voice_profile="voice_slot_B",
            ),
            DialogueTurn(
                order=2,
                speaker="David",
                text="Sounds good.",
                slash_reading="Sounds good. [chuckles]",
                cloze_text="{{c1::Sounds good}} [sighs].",
                tone_emotion="[laughs]",
                pace=None,
                voice_profile="voice_slot_C",
            ),
        ),
    )

    rendered = FpdfStudyPdfRenderer().render(material)
    cloze_content = _extract_pdf_text(rendered.cloze_pdf)
    full_content = _extract_pdf_text(rendered.full_text_pdf)

    for leaked_tag in (
        "[excited]",
        "[thoughtful]",
        "[calm]",
        "[whispering, tense]",
        "[sighs]",
        "[whispers]",
        "[rushed]",
        "[laughs]",
        "[slowly]",
        "[chuckles]",
    ):
        assert leaked_tag not in cloze_content
        assert leaked_tag not in full_content

    assert "Negotiating deadlines [1]" in cloze_content
    assert "Negotiating deadlines [1]" in full_content
    assert "Hedging expressions" in cloze_content
    assert "Maya" in cloze_content
    assert "hesitant" in cloze_content
    assert "pace: natural" in cloze_content
    assert "phrasal verb" in cloze_content
    assert "Come closer / we need to talk." in full_content
    assert "Sounds good." in full_content
    assert "/  /" not in full_content
    assert r"_____________ \(phrasal verb\) to Friday?" in cloze_content
    assert format_cloze_for_pdf("{{c1::[rushed] push back}}") == format_cloze_for_pdf(
        "{{c1::push back}}"
    )
