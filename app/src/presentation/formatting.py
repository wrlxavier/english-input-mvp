"""Pure formatting helpers for rendering study content in HTML templates."""

import re
from dataclasses import dataclass
from typing import Literal

_CLOZE_PATTERN = re.compile(r"\{\{c\d+::(.*?)(?:::(.*?))?\}\}", re.DOTALL)


@dataclass(frozen=True, slots=True)
class ClozeSegment:
    """Single text or interactive blank fragment parsed from ``cloze_text``."""

    kind: Literal["text", "blank"]
    value: str
    hint: str | None = None
    index: int | None = None
    width: int = 12


def parse_cloze_segments(cloze_text: str) -> tuple[ClozeSegment, ...]:
    """Parse Anki-style ``{{c1::answer}}`` markers into structured segments.

    Optional hints (``{{c1::answer::hint}}``) are preserved on blank segments.
    Plain text without cloze markers is returned as a single ``text`` segment.
    """
    segments: list[ClozeSegment] = []
    cursor = 0
    blank_index = 0

    for match in _CLOZE_PATTERN.finditer(cloze_text):
        start, end = match.span()
        if start > cursor:
            segments.append(ClozeSegment(kind="text", value=cloze_text[cursor:start]))

        answer = match.group(1).strip()
        raw_hint = match.group(2)
        hint = raw_hint.strip() if raw_hint and raw_hint.strip() else None
        width = min(max(len(answer) + 2, 8), 28)

        segments.append(
            ClozeSegment(
                kind="blank",
                value=answer,
                hint=hint,
                index=blank_index,
                width=width,
            )
        )
        blank_index += 1
        cursor = end

    if cursor < len(cloze_text):
        segments.append(ClozeSegment(kind="text", value=cloze_text[cursor:]))

    if not segments:
        segments.append(ClozeSegment(kind="text", value=cloze_text))

    return tuple(segments)


def extract_cloze_answers(cloze_text: str) -> tuple[str, ...]:
    """Return expected answer strings for each blank in ``cloze_text``."""
    return tuple(
        segment.value
        for segment in parse_cloze_segments(cloze_text)
        if segment.kind == "blank"
    )


def split_slash_chunks(slash_reading: str) -> tuple[str, ...]:
    """Split ``slash_reading`` into trimmed non-empty phrasing chunks."""
    chunks = tuple(part.strip() for part in slash_reading.split("/") if part.strip())
    return chunks if chunks else (slash_reading.strip(),)
