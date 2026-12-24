"""Study material domain entities."""

from dataclasses import dataclass

from domain._validation import normalize_optional_text, require_non_empty_text
from domain.errors import InvalidStudyMaterialError
from domain.exposure import ExposureMetadata


def _require_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise InvalidStudyMaterialError(f"{field_name} must be a positive integer.")


@dataclass(frozen=True, slots=True)
class DialogueTurn:
    """Single spoken turn inside a monologue or multi-speaker study material."""

    order: int
    speaker: str
    text: str
    slash_reading: str
    cloze_text: str
    tone_emotion: str | None = None
    pace: str | None = None
    voice_profile: str | None = None
    tts_text: str | None = None

    def __post_init__(self) -> None:
        """Validate required turn fields and normalize optional delivery cues."""
        _require_positive_int(self.order, "turn order")
        object.__setattr__(
            self,
            "speaker",
            require_non_empty_text(self.speaker, "speaker"),
        )
        object.__setattr__(
            self,
            "text",
            require_non_empty_text(self.text, "text"),
        )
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
            "tone_emotion",
            normalize_optional_text(self.tone_emotion),
        )
        object.__setattr__(
            self,
            "pace",
            normalize_optional_text(self.pace),
        )
        object.__setattr__(
            self,
            "voice_profile",
            normalize_optional_text(self.voice_profile),
        )
        object.__setattr__(
            self,
            "tts_text",
            normalize_optional_text(self.tts_text),
        )

    @property
    def audio_text(self) -> str:
        """Return expressive TTS text when supplied, otherwise clean ``text``."""
        return self.tts_text if self.tts_text is not None else self.text


@dataclass(frozen=True, slots=True)
class StudyMaterial:
    """Aggregate root representing validated input for bundle generation."""

    topic: str
    target_level: str
    turns: tuple[DialogueTurn, ...]
    noticing_focus: str | None = None
    exposure_metadata: ExposureMetadata | None = None

    def __post_init__(self) -> None:
        """Enforce invariants across metadata and dialogue turns."""
        object.__setattr__(
            self,
            "topic",
            require_non_empty_text(self.topic, "topic"),
        )
        object.__setattr__(
            self,
            "target_level",
            require_non_empty_text(self.target_level, "target_level"),
        )
        object.__setattr__(
            self,
            "noticing_focus",
            normalize_optional_text(self.noticing_focus),
        )

        turns_tuple = tuple(self.turns)
        if not turns_tuple:
            raise InvalidStudyMaterialError(
                "turns must contain at least one DialogueTurn."
            )

        seen_orders: set[int] = set()
        for turn in turns_tuple:
            if turn.order in seen_orders:
                raise InvalidStudyMaterialError(
                    f"Duplicate dialogue turn order: {turn.order}."
                )
            seen_orders.add(turn.order)

        object.__setattr__(self, "turns", turns_tuple)

    @property
    def ordered_turns(self) -> tuple[DialogueTurn, ...]:
        """Return turns sorted in ascending order."""
        return tuple(sorted(self.turns, key=lambda turn: turn.order))
