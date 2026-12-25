"""Pure-Python PDF worksheet renderer built with fpdf2."""

from __future__ import annotations

import re
import unicodedata
from typing import Final

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from application.ports.pdf import RenderedStudyPdfs
from domain import DialogueTurn, StudyMaterial, strip_audio_tags

_CLOZE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\{\{c\d+::(.*?)(?:::(.*?))?\}\}",
    re.DOTALL,
)
_SLASH_SPACING_PATTERN: Final[re.Pattern[str]] = re.compile(r"(?:\s*/\s*)+")
_LEADING_TRAILING_SLASH_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(?:\s*/\s*)+|(?:\s*/\s*)+$"
)
_EM_DASH_PATTERN: Final[re.Pattern[str]] = re.compile(r"\s*\u2014\s*")

_TYPOGRAPHY_REPLACEMENTS: Final[dict[str, str]] = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2026": "...",
    "\u00a0": " ",
    "\u2022": "*",
}

_INK_DARK: Final[tuple[int, int, int]] = (31, 36, 40)
_INK_MUTED: Final[tuple[int, int, int]] = (88, 96, 105)
_ACCENT: Final[tuple[int, int, int]] = (15, 118, 110)
_DIVIDER: Final[tuple[int, int, int]] = (218, 213, 204)

_MIN_BLANK_UNDERSCORES: Final[int] = 12
_MAX_BLANK_UNDERSCORES: Final[int] = 28
_CONTENT_WIDTH_MM: Final[float] = 174.0  # A4 210mm - 18mm left - 18mm right


def sanitize_pdf_text(text: str) -> str:
    """Strip inline Audio Tags and normalize Unicode for core Helvetica."""
    cleaned = _EM_DASH_PATTERN.sub(" - ", strip_audio_tags(text))
    for source, target in _TYPOGRAPHY_REPLACEMENTS.items():
        cleaned = cleaned.replace(source, target)

    try:
        cleaned.encode("latin-1")
        return cleaned
    except UnicodeEncodeError:
        folded = unicodedata.normalize("NFKD", cleaned)
        return folded.encode("latin-1", errors="replace").decode("latin-1")


def format_cloze_for_pdf(cloze_text: str) -> str:
    """Strip Audio Tags and replace ``{{c1::answer}}`` markers with blanks."""
    cleaned_cloze = strip_audio_tags(cloze_text)

    def _replace(match: re.Match[str]) -> str:
        answer = match.group(1).strip()
        raw_hint = match.group(2)
        hint = raw_hint.strip() if raw_hint and raw_hint.strip() else None
        blank_len = min(
            max(len(answer) + 4, _MIN_BLANK_UNDERSCORES),
            _MAX_BLANK_UNDERSCORES,
        )
        blank = "_" * blank_len
        if hint is not None:
            return f"{blank} ({hint})"
        return blank

    return _CLOZE_PATTERN.sub(_replace, cleaned_cloze)


def format_slash_reading_for_pdf(slash_reading: str) -> str:
    """Strip Audio Tags and normalize slash spacing for parallel reading."""
    without_tags = strip_audio_tags(slash_reading)
    trimmed = _LEADING_TRAILING_SLASH_PATTERN.sub("", without_tags.strip())
    normalized = _SLASH_SPACING_PATTERN.sub(" / ", trimmed)
    return normalized


class _StudyWorksheetPdf(FPDF):
    """A4 PDF document with a minimal footer showing sheet title and page count."""

    def __init__(self, *, footer_label: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self._footer_label = sanitize_pdf_text(footer_label)
        self.set_margins(left=18, top=16, right=18)
        self.set_auto_page_break(auto=True, margin=18)
        self.alias_nb_pages()

    def footer(self) -> None:
        """Draw a quiet page footer suitable for printing and tablets."""
        self.set_y(-13)
        self.set_draw_color(*_DIVIDER)
        self.set_line_width(0.2)
        self.line(18, self.get_y(), 192, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", size=8)
        self.set_text_color(*_INK_MUTED)
        self.cell(
            134,
            5,
            self._footer_label,
            new_x=XPos.RIGHT,
            new_y=YPos.TOP,
        )
        self.cell(
            40,
            5,
            f"Page {self.page_no()} / {{nb}}",
            align="R",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )


def _render_header(
    pdf: _StudyWorksheetPdf,
    *,
    eyebrow: str,
    title: str,
    instruction: str,
    material: StudyMaterial,
) -> None:
    # Subtle top accent bar
    pdf.set_fill_color(*_ACCENT)
    pdf.rect(18, 14, _CONTENT_WIDTH_MM, 1.8, style="F")
    pdf.set_y(19)

    # Eyebrow label
    pdf.set_font("Helvetica", style="B", size=8.5)
    pdf.set_text_color(*_ACCENT)
    pdf.cell(
        _CONTENT_WIDTH_MM,
        5,
        sanitize_pdf_text(eyebrow.upper()),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(1)

    # Main document title + topic
    pdf.set_font("Helvetica", style="B", size=17)
    pdf.set_text_color(*_INK_DARK)
    pdf.multi_cell(
        _CONTENT_WIDTH_MM,
        8,
        sanitize_pdf_text(material.topic),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(1.5)

    # Metadata row
    turn_count = len(material.turns)
    turn_label = "turn" if turn_count == 1 else "turns"
    meta_text = (
        f"{title}   |   Level: {material.target_level}   |   {turn_count} {turn_label}"
    )
    pdf.set_font("Helvetica", size=9.5)
    pdf.set_text_color(*_INK_MUTED)
    pdf.cell(
        _CONTENT_WIDTH_MM,
        5.5,
        sanitize_pdf_text(meta_text),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2.5)

    # Optional noticing focus callout
    clean_noticing_focus = (
        strip_audio_tags(material.noticing_focus) if material.noticing_focus else ""
    )
    if clean_noticing_focus:
        pdf.set_draw_color(*_ACCENT)
        pdf.set_line_width(0.35)
        start_y = pdf.get_y()
        pdf.set_xy(22, start_y + 2.5)
        pdf.set_font("Helvetica", style="B", size=9)
        pdf.set_text_color(*_ACCENT)
        pdf.cell(
            _CONTENT_WIDTH_MM - 8,
            4.5,
            "NOTICING FOCUS",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.set_x(22)
        pdf.set_font("Helvetica", size=10)
        pdf.set_text_color(*_INK_DARK)
        pdf.multi_cell(
            _CONTENT_WIDTH_MM - 8,
            5.5,
            sanitize_pdf_text(clean_noticing_focus),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        end_y = pdf.get_y() + 2.5
        box_height = end_y - start_y
        # Draw soft box behind text by framing cleanly (border + left stripe)
        pdf.set_fill_color(*_ACCENT)
        pdf.rect(18, start_y, 1.4, box_height, style="F")
        pdf.set_draw_color(*_DIVIDER)
        pdf.set_line_width(0.25)
        pdf.rect(18, start_y, _CONTENT_WIDTH_MM, box_height, style="D")
        pdf.set_y(end_y + 3.5)

    # Instruction line
    pdf.set_font("Helvetica", style="I", size=9.5)
    pdf.set_text_color(*_INK_MUTED)
    pdf.multi_cell(
        _CONTENT_WIDTH_MM,
        5,
        sanitize_pdf_text(instruction),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2.5)
    pdf.set_draw_color(*_DIVIDER)
    pdf.set_line_width(0.35)
    pdf.line(18, pdf.get_y(), 192, pdf.get_y())
    pdf.ln(5)


def _render_turn(
    pdf: _StudyWorksheetPdf,
    *,
    turn: DialogueTurn,
    body_text: str,
    line_height: float,
    bottom_gap: float,
) -> None:
    if pdf.get_y() > 248:
        pdf.add_page()

    # Turn index + speaker + optional tone/pace cues
    pdf.set_font("Helvetica", style="B", size=10.5)
    pdf.set_text_color(*_ACCENT)
    pdf.cell(9, 6, f"{turn.order:02d}", new_x=XPos.RIGHT, new_y=YPos.TOP)

    pdf.set_text_color(*_INK_DARK)
    speaker_label = sanitize_pdf_text(turn.speaker)
    speaker_width = min(max(pdf.get_string_width(speaker_label) + 4, 16), 70)
    pdf.cell(
        speaker_width,
        6,
        speaker_label,
        new_x=XPos.RIGHT,
        new_y=YPos.TOP,
    )

    cues: list[str] = []
    if turn.tone_emotion:
        clean_tone = strip_audio_tags(turn.tone_emotion)
        if clean_tone:
            cues.append(clean_tone)
    if turn.pace:
        clean_pace = strip_audio_tags(turn.pace)
        if clean_pace:
            cues.append(f"pace: {clean_pace}")
    if cues:
        pdf.set_font("Helvetica", style="I", size=9.5)
        pdf.set_text_color(*_INK_MUTED)
        cue_text = sanitize_pdf_text(f"-  {' | '.join(cues)}")
        remaining_width = max(_CONTENT_WIDTH_MM - 9 - speaker_width, 30)
        pdf.cell(
            remaining_width,
            6,
            cue_text,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    else:
        pdf.ln(6)

    pdf.ln(1)
    pdf.set_x(27)
    pdf.set_font("Helvetica", size=11.5)
    pdf.set_text_color(*_INK_DARK)
    pdf.multi_cell(
        _CONTENT_WIDTH_MM - 9,
        line_height,
        sanitize_pdf_text(body_text),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.ln(bottom_gap)
    pdf.set_draw_color(*_DIVIDER)
    pdf.set_line_width(0.18)
    pdf.line(18, pdf.get_y(), 192, pdf.get_y())
    pdf.ln(4.5)


class FpdfStudyPdfRenderer:
    """Render Cloze and Full-Text Slash Reading A4 worksheets using fpdf2."""

    def render(self, material: StudyMaterial) -> RenderedStudyPdfs:
        """Render both PDF worksheets for the provided study material."""
        cloze_pdf = self._render_cloze_pdf(material)
        full_text_pdf = self._render_full_text_pdf(material)
        return RenderedStudyPdfs(
            cloze_pdf=cloze_pdf,
            full_text_pdf=full_text_pdf,
        )

    def _render_cloze_pdf(self, material: StudyMaterial) -> bytes:
        clean_topic = strip_audio_tags(material.topic)
        short_topic = clean_topic[:48] + "..." if len(clean_topic) > 51 else clean_topic
        pdf = _StudyWorksheetPdf(
            footer_label=f"Dictation Cloze Worksheet  |  {short_topic}",
        )
        pdf.add_page()
        _render_header(
            pdf,
            eyebrow="Dictation Cloze Worksheet",
            title="Fill in the blanks",
            instruction=(
                "Listen to audio.mp3 and write the missing words or chunks "
                "on each blank line. Replay as needed."
            ),
            material=material,
        )
        for turn in material.ordered_turns:
            _render_turn(
                pdf,
                turn=turn,
                body_text=format_cloze_for_pdf(turn.cloze_text),
                line_height=9.2,
                bottom_gap=4.5,
            )
        return bytes(pdf.output())

    def _render_full_text_pdf(self, material: StudyMaterial) -> bytes:
        clean_topic = strip_audio_tags(material.topic)
        short_topic = clean_topic[:48] + "..." if len(clean_topic) > 51 else clean_topic
        pdf = _StudyWorksheetPdf(
            footer_label=f"Full Text & Slash Reading  |  {short_topic}",
        )
        pdf.add_page()
        _render_header(
            pdf,
            eyebrow="Full Text & Slash Reading  |  Answer Key",
            title="Parallel reading & answer check",
            instruction=(
                "Read phrase-by-phrase along the / markers to check your "
                "dictation and practice shadowing."
            ),
            material=material,
        )
        for turn in material.ordered_turns:
            _render_turn(
                pdf,
                turn=turn,
                body_text=format_slash_reading_for_pdf(turn.slash_reading),
                line_height=7.6,
                bottom_gap=3.8,
            )
        return bytes(pdf.output())
