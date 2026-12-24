"""Use case for orchestrating stateless study bundle generation."""

import re
import unicodedata
from dataclasses import dataclass, replace

from application.ports import AudioSynthesizer, BundlePackager, PdfRenderer
from domain import StudyMaterial

AUDIO_FILENAME = "audio.mp3"
CLOZE_PDF_FILENAME = "01_dictation_cloze.pdf"
FULL_TEXT_PDF_FILENAME = "02_full_text_slash_reading.pdf"
BUNDLE_ENTRIES: tuple[str, str, str] = (
    AUDIO_FILENAME,
    CLOZE_PDF_FILENAME,
    FULL_TEXT_PDF_FILENAME,
)

_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")


def build_bundle_filename(topic: str) -> str:
    """Build a safe lowercase ``.zip`` download filename from a topic string."""
    normalized = (
        unicodedata.normalize("NFKD", topic).encode("ascii", "ignore").decode("ascii")
    )
    slug = _NON_SLUG_RE.sub("-", normalized.lower()).strip("-")
    if not slug:
        slug = "study-material"
    slug = slug[:80].rstrip("-") or "study-material"
    return f"{slug}.zip"


@dataclass(frozen=True, slots=True)
class StudyBundle:
    """Generated in-memory ZIP archive ready for HTTP streaming."""

    filename: str
    content: bytes
    entries: tuple[str, ...] = BUNDLE_ENTRIES


class GenerateStudyBundleUseCase:
    """Orchestrate audio synthesis, PDF rendering, and ZIP packaging."""

    def __init__(
        self,
        *,
        audio_synthesizer: AudioSynthesizer,
        pdf_renderer: PdfRenderer,
        bundle_packager: BundlePackager,
    ) -> None:
        """Initialize the use case with required infrastructure ports."""
        self._audio_synthesizer = audio_synthesizer
        self._pdf_renderer = pdf_renderer
        self._bundle_packager = bundle_packager

    def execute(self, material: StudyMaterial) -> StudyBundle:
        """Generate a study bundle containing audio and both PDF worksheets."""
        ordered_material = replace(material, turns=material.ordered_turns)
        audio_bytes = self._audio_synthesizer.synthesize(ordered_material)
        pdfs = self._pdf_renderer.render(ordered_material)
        zip_bytes = self._bundle_packager.package(
            {
                AUDIO_FILENAME: audio_bytes,
                CLOZE_PDF_FILENAME: pdfs.cloze_pdf,
                FULL_TEXT_PDF_FILENAME: pdfs.full_text_pdf,
            }
        )
        return StudyBundle(
            filename=build_bundle_filename(ordered_material.topic),
            content=zip_bytes,
            entries=BUNDLE_ENTRIES,
        )
