"""Port contract for synthesizing spoken audio from study material."""

from typing import Protocol

from domain import StudyMaterial


class AudioSynthesizer(Protocol):
    """Synthesize study material turns into a single MP3 byte payload."""

    def synthesize(self, material: StudyMaterial) -> bytes:
        """Return synthesized MP3 bytes for the provided study material."""
