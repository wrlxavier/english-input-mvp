"""Port contract for rendering printable study material PDF worksheets."""

from dataclasses import dataclass
from typing import Protocol

from domain import StudyMaterial


@dataclass(frozen=True, slots=True)
class RenderedStudyPdfs:
    """Pair of PDF worksheets rendered for a single study material."""

    cloze_pdf: bytes
    full_text_pdf: bytes


class PdfRenderer(Protocol):
    """Render dictation cloze and full-text slash-reading PDF documents."""

    def render(self, material: StudyMaterial) -> RenderedStudyPdfs:
        """Return rendered bytes for both study material PDF worksheets."""
