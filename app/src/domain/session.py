"""Study session domain entities and value objects."""

import math
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Self

from domain._validation import normalize_optional_text, require_non_empty_text
from domain.identifiers import SessionId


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
    """Exportable cloze flashcard candidate derived from a session."""

    cloze_sentence: str
    target_chunk: str
    contextual_meaning: str
    audio_turn_order: int | None = None

    def __post_init__(self) -> None:
        """Validate required cloze fields and optional turn reference."""
        object.__setattr__(
            self,
            "cloze_sentence",
            require_non_empty_text(self.cloze_sentence, "cloze_sentence"),
        )
        object.__setattr__(
            self,
            "target_chunk",
            require_non_empty_text(self.target_chunk, "target_chunk"),
        )
        object.__setattr__(
            self,
            "contextual_meaning",
            require_non_empty_text(self.contextual_meaning, "contextual_meaning"),
        )
        if self.audio_turn_order is not None:
            _require_positive_int(self.audio_turn_order, "audio_turn_order")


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
        """Enforce session invariants across prompts, turns, and candidates."""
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
                    "Anki candidate references unknown audio_turn_order: "
                    f"{candidate.audio_turn_order}."
                )

        object.__setattr__(self, "turns", turns_tuple)
        object.__setattr__(self, "anki_candidates", candidates_tuple)

    def with_audio(self, has_audio: bool) -> Self:
        """Return a copy of the session with updated audio availability."""
        return replace(self, has_audio=has_audio)
