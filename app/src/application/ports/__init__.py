"""Abstract ports defining external boundaries for the application layer."""

from application.ports.audio import AudioSynthesizer, SynthesizedAudio
from application.ports.packaging import BundlePackager
from application.ports.pdf import PdfRenderer, RenderedStudyPdfs

__all__ = [
    "AudioSynthesizer",
    "BundlePackager",
    "PdfRenderer",
    "RenderedStudyPdfs",
    "SynthesizedAudio",
]
