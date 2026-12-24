"""Study session domain entities and value objects."""

import math
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Self

from domain._validation import normalize_optional_text, require_non_empty_text
from domain.identifiers import SessionId

_CLOZE_MARKER_RE = re.compile(r"\{\{c\d+::", re.IGNORECASE)
_BOLD_TAG_RE = re.compile(r"<b>(.*?)</b>", re.DOTALL | re.IGNORECASE)
_IPA_BOLD_RE = re.compile(r"^<b>/([^/]+)/</b>$")
_UNSAFE_TSV_CHARS_RE = re.compile(r"[\t\r\n]")


def _require_tsv_safe(value: str, field_name: str) -> str:
    """Reject literal tabs and line breaks so values export cleanly to TSV."""
    if _UNSAFE_TSV_CHARS_RE.search(value):
        raise ValueError(f"{field_name} must not contain tab or newline characters.")
    return value


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _require_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field_name} must be a positive integer.")


def _validate_optional_timestamp(value: float | None, field_name: str) -> None:
    if value is None:
        return
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise ValueError(f"{field_name} must be a finite non-negative number.")


@dataclass(frozen=True, slots=True)
class DialogueTurn:
    """Single spoken turn inside a study session dialogue."""

    order: int
    speaker: str
    tone_emotion: str
    pace: str
    text: str
    slash_reading: str
    cloze_text: str
    voice_profile: str | None = None
    start_sec: float | None = None
    end_sec: float | None = None

    def __post_init__(self) -> None:
        """Validate required turn fields and optional timestamp metadata."""
        _require_positive_int(self.order, "turn order")
        object.__setattr__(
            self, "speaker", require_non_empty_text(self.speaker, "speaker")
        )
        object.__setattr__(
            self,
            "tone_emotion",
            require_non_empty_text(self.tone_emotion, "tone_emotion"),
        )
        object.__setattr__(self, "pace", require_non_empty_text(self.pace, "pace"))
        object.__setattr__(self, "text", require_non_empty_text(self.text, "text"))
        object.__setattr__(
            self,
            "slash_reading",
            require_non_empty_text(self.slash_reading, "slash_reading"),
        )
        object.__setattr__(
            self,
            "cloze_text",
            require_non_empty_text(self.cloze_text, "cloze_text"),
        )
        object.__setattr__(
            self,
            "voice_profile",
            normalize_optional_text(self.voice_profile),
        )
        _validate_optional_timestamp(self.start_sec, "start_sec")
        _validate_optional_timestamp(self.end_sec, "end_sec")
        if (
            self.start_sec is not None
            and self.end_sec is not None
            and self.end_sec < self.start_sec
        ):
            raise ValueError("end_sec must be greater than or equal to start_sec.")


@dataclass(frozen=True, slots=True)
class AnkiCandidate:
    """Exportable monolingual contextual flashcard for Anki Basic note import."""

    front_sentence: str
    target_chunk: str
    pronunciation_ipa: str
    usage_explanation: str
    synonyms: str = ""
    audio_turn_order: int | None = None

    def __post_init__(self) -> None:
        """Validate monolingual flashcard invariants and TSV safety."""
        raw_front = _require_tsv_safe(self.front_sentence, "front_sentence")
        front = require_non_empty_text(raw_front, "front_sentence")
        if _CLOZE_MARKER_RE.search(front):
            raise ValueError(
                "front_sentence must use <b>...</b> highlighting instead of "
                "cloze syntax ({{c1::...}})."
            )
        bold_matches = _BOLD_TAG_RE.findall(front)
        if len(bold_matches) != 1 or not bold_matches[0].strip():
            raise ValueError(
                "front_sentence must contain exactly one non-empty <b>...</b> tag."
            )

        raw_chunk = _require_tsv_safe(self.target_chunk, "target_chunk")
        chunk = require_non_empty_text(raw_chunk, "target_chunk")

        raw_ipa = _require_tsv_safe(self.pronunciation_ipa, "pronunciation_ipa")
        ipa = require_non_empty_text(raw_ipa, "pronunciation_ipa")
        ipa_match = _IPA_BOLD_RE.fullmatch(ipa)
        if ipa_match is None or not ipa_match.group(1).strip():
            raise ValueError("pronunciation_ipa must be formatted as <b>/.../</b>.")

        raw_synonyms = _require_tsv_safe(self.synonyms, "synonyms")
        synonyms = raw_synonyms.strip()

        raw_explanation = _require_tsv_safe(self.usage_explanation, "usage_explanation")
        explanation = require_non_empty_text(raw_explanation, "usage_explanation")

        if self.audio_turn_order is not None:
            _require_positive_int(self.audio_turn_order, "audio_turn_order")

        object.__setattr__(self, "front_sentence", front)
        object.__setattr__(self, "target_chunk", chunk)
        object.__setattr__(self, "pronunciation_ipa", ipa)
        object.__setattr__(self, "synonyms", synonyms)
        object.__setattr__(self, "usage_explanation", explanation)


@dataclass(frozen=True, slots=True)
class RecallNote:
    """Closed-book free recall markdown note tied to a study session."""

    session_id: SessionId
    content: str
    updated_at: datetime | None = None

    def __post_init__(self) -> None:
        """Normalize line endings for portable markdown storage."""
        normalized = self.content.replace("\r\n", "\n").replace("\r", "\n")
        object.__setattr__(self, "content", normalized)


@dataclass(frozen=True, slots=True)
class StudySession:
    """Aggregate root representing an imported active-study session."""

    session_id: SessionId
    topic: str
    target_level: str
    noticing_focus: str
    turns: tuple[DialogueTurn, ...]
    speaking_prompt: str
    writing_prompt: str
    wcf_focus: str
    anki_candidates: tuple[AnkiCandidate, ...] = ()
    has_audio: bool = False
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        """Enforce session invariants across prompts, turns, and Anki cards."""
        object.__setattr__(self, "topic", require_non_empty_text(self.topic, "topic"))
        object.__setattr__(
            self,
            "target_level",
            require_non_empty_text(self.target_level, "target_level"),
        )
        object.__setattr__(
            self,
            "noticing_focus",
            require_non_empty_text(self.noticing_focus, "noticing_focus"),
        )
        object.__setattr__(
            self,
            "speaking_prompt",
            require_non_empty_text(self.speaking_prompt, "speaking_prompt"),
        )
        object.__setattr__(
            self,
            "writing_prompt",
            require_non_empty_text(self.writing_prompt, "writing_prompt"),
        )
        object.__setattr__(
            self,
            "wcf_focus",
            require_non_empty_text(self.wcf_focus, "wcf_focus"),
        )

        turns_tuple = tuple(self.turns)
        if not turns_tuple:
            raise ValueError("turns must contain at least one DialogueTurn.")

        seen_orders: set[int] = set()
        for turn in turns_tuple:
            if turn.order in seen_orders:
                raise ValueError(f"Duplicate dialogue turn order: {turn.order}.")
            seen_orders.add(turn.order)

        candidates_tuple = tuple(self.anki_candidates)
        for candidate in candidates_tuple:
            if (
                candidate.audio_turn_order is not None
                and candidate.audio_turn_order not in seen_orders
            ):
                raise ValueError(
                    "Anki candidate references unknown "
                    f"audio_turn_order: {candidate.audio_turn_order}."
                )

        object.__setattr__(self, "turns", turns_tuple)
        object.__setattr__(self, "anki_candidates", candidates_tuple)

    def with_audio(self, has_audio: bool) -> Self:
        """Return a copy of the session with updated audio availability."""
        return replace(self, has_audio=has_audio)
