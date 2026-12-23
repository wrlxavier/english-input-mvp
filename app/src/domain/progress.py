"""Progress log domain entity and invariants."""

import datetime as dt
import math
from dataclasses import dataclass

from domain._validation import require_non_empty_text
from domain.errors import InvalidShadowingScoreError
from domain.identifiers import SessionId


def _validate_shadowing_pct(value: int | float) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
        or value > 100
    ):
        raise InvalidShadowingScoreError(value)


@dataclass(frozen=True, slots=True)
class ProgressEntry:
    """Single row recorded in the study progress log (``progress.csv``)."""

    date: dt.date
    session_id: SessionId
    topic: str
    structures_seen: str = ""
    listening_gaps: str = ""
    speaking_errors: str = ""
    writing_errors: str = ""
    wcf_focus: str = ""
    shadowing_pct: int | float = 0
    notes: str = ""

    def __post_init__(self) -> None:
        """Validate required progress fields and shadowing score bounds."""
        object.__setattr__(self, "topic", require_non_empty_text(self.topic, "topic"))
        _validate_shadowing_pct(self.shadowing_pct)
        object.__setattr__(self, "structures_seen", self.structures_seen.strip())
        object.__setattr__(self, "listening_gaps", self.listening_gaps.strip())
        object.__setattr__(self, "speaking_errors", self.speaking_errors.strip())
        object.__setattr__(self, "writing_errors", self.writing_errors.strip())
        object.__setattr__(self, "wcf_focus", self.wcf_focus.strip())
        object.__setattr__(self, "notes", self.notes.strip())
