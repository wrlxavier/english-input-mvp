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
    SynthesizedAudio,
)
from application.use_cases import (
    ARTIFACTS_DIR,
    AUDIO_FILENAME,
    AUDIO_PARTS_DIR,
    CLOZE_PDF_FILENAME,
    CORE_BUNDLE_ENTRIES,
    EXPOSURE_JSON_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    MATERIAL_JSON_FILENAME,
    PROMPT_OPTIONS_FILENAME,
    PROMPT_TEXT_FILENAME,
    BundleArtifactsInput,
    GenerateStudyBundleUseCase,
    StudyBundle,
    build_bundle_filename,
)

__all__ = [
    "ARTIFACTS_DIR",
    "AUDIO_FILENAME",
    "AUDIO_PARTS_DIR",
    "ApplicationError",
    "AudioConfigurationError",
    "AudioSynthesisError",
    "AudioSynthesizer",
    "BundleArtifactsInput",
    "BundlePackager",
    "CLOZE_PDF_FILENAME",
    "CORE_BUNDLE_ENTRIES",
    "EXPOSURE_JSON_FILENAME",
    "FULL_TEXT_PDF_FILENAME",
    "GenerateStudyBundleUseCase",
    "MATERIAL_JSON_FILENAME",
    "PROMPT_OPTIONS_FILENAME",
    "PROMPT_TEXT_FILENAME",
    "PdfRenderer",
    "RenderedStudyPdfs",
    "StudyBundle",
    "SynthesizedAudio",
    "build_bundle_filename",
]
