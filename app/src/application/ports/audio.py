"""Port contract for synthesizing spoken audio from study material."""

from dataclasses import dataclass
from typing import Protocol

from domain import StudyMaterial


@dataclass(frozen=True, slots=True)
class SynthesizedAudio:
    """Merged audio and individual per-turn MP3 clips produced by synthesis."""

    merged_mp3: bytes
    turn_clips: tuple[tuple[str, bytes], ...] = ()


class AudioSynthesizer(Protocol):
    """Synthesize study material turns into merged MP3 and partial turn clips."""

    def synthesize(self, material: StudyMaterial) -> SynthesizedAudio:
        """Return merged MP3 bytes and named per-turn MP3 clips."""
