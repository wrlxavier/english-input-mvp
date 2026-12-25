"""Pure helpers for stripping ElevenLabs inline Audio Tags from text."""

from __future__ import annotations

import re
from typing import Final

# Matches single-level bracketed performance cues containing at least one ASCII
# letter (e.g. "[whispers]", "[whispering, tense]", "[2-second pause]"), leaving
# numeric references such as "[1]" or "[2026]" and cloze markers "{{c1::...}}" intact.
_AUDIO_TAG_RE: Final[re.Pattern[str]] = re.compile(
    r"\[[^\[\]\r\n]*[A-Za-z][^\[\]\r\n]*\]"
)
_HORIZONTAL_SPACES_RE: Final[re.Pattern[str]] = re.compile(r"[ \t]{2,}")
_SPACE_BEFORE_PUNCT_RE: Final[re.Pattern[str]] = re.compile(r"[ \t]+([,.;:!?\)])")
_SPACE_AFTER_OPEN_PAREN_RE: Final[re.Pattern[str]] = re.compile(r"(\()[ \t]+")


def contains_audio_tags(text: str) -> bool:
    """Return whether ``text`` contains any inline ``[...]`` Audio Tag pattern."""
    return _AUDIO_TAG_RE.search(text) is not None


def strip_audio_tags(text: str) -> str:
    """Remove bracketed ElevenLabs Audio Tags and tidy affected whitespace.

    If ``text`` contains no Audio Tags, it is returned unchanged so legitimate
    formatting (cloze blanks, slash-reading separators, ellipses, numeric
    references) is never altered unexpectedly.

    Nested malformed tags (e.g. ``"[whispering [quietly]]"``) are stripped
    iteratively until no Audio Tag patterns remain.
    """
    cleaned = text
    removed_any = False

    while True:
        updated, count = _AUDIO_TAG_RE.subn(" ", cleaned)
        if count == 0:
            break
        cleaned = updated
        removed_any = True

    if not removed_any:
        return text

    lines = cleaned.splitlines()
    normalized_lines: list[str] = []
    for line in lines:
        tidied = _HORIZONTAL_SPACES_RE.sub(" ", line)
        tidied = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", tidied)
        tidied = _SPACE_AFTER_OPEN_PAREN_RE.sub(r"\1", tidied)
        tidied = tidied.strip(" \t")
        if tidied:
            normalized_lines.append(tidied)

    return "\n".join(normalized_lines)
