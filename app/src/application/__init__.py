"""Application layer: use cases, ports, and errors for bundle generation.

This layer coordinates domain objects through abstract ports/interfaces and
must not depend on FastAPI, Starlette, Pydantic, HTTP clients, or concrete
infrastructure/presentation implementations.
"""

from application.errors import (
    ApplicationError,
    AudioConfigurationError,
    AudioSynthesisError,
)
from application.ports import (
    AudioSynthesizer,
    BundlePackager,
    PdfRenderer,
    RenderedStudyPdfs,
)
from application.use_cases import (
    AUDIO_FILENAME,
    BUNDLE_ENTRIES,
    CLOZE_PDF_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    GenerateStudyBundleUseCase,
    StudyBundle,
    build_bundle_filename,
)

__all__ = [
    "AUDIO_FILENAME",
    "ApplicationError",
    "AudioConfigurationError",
    "AudioSynthesisError",
    "AudioSynthesizer",
    "BUNDLE_ENTRIES",
    "BundlePackager",
    "CLOZE_PDF_FILENAME",
    "FULL_TEXT_PDF_FILENAME",
    "GenerateStudyBundleUseCase",
    "PdfRenderer",
    "RenderedStudyPdfs",
    "StudyBundle",
    "build_bundle_filename",
]
