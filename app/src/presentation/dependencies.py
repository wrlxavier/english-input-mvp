"""Shared dependency wiring for FastAPI routes."""

from typing import Annotated

from fastapi import Depends

from application import (
    AudioSynthesizer,
    BundlePackager,
    GenerateStudyBundleUseCase,
    PdfRenderer,
)
from infrastructure.audio import ElevenLabsAudioSynthesizer
from infrastructure.config.settings import Settings, get_settings
from infrastructure.packaging import InMemoryZipPackager
from infrastructure.pdf import FpdfStudyPdfRenderer


def get_app_settings() -> Settings:
    """Return runtime application settings."""
    return get_settings()


SettingsDependency = Annotated[Settings, Depends(get_app_settings)]


def get_audio_synthesizer(settings: SettingsDependency) -> AudioSynthesizer:
    """Provide the ElevenLabs audio synthesizer configured from settings."""
    return ElevenLabsAudioSynthesizer.from_settings(settings)


AudioSynthesizerDependency = Annotated[
    AudioSynthesizer,
    Depends(get_audio_synthesizer),
]


def get_pdf_renderer() -> PdfRenderer:
    """Provide the fpdf2-based study worksheet PDF renderer."""
    return FpdfStudyPdfRenderer()


PdfRendererDependency = Annotated[PdfRenderer, Depends(get_pdf_renderer)]


def get_bundle_packager() -> BundlePackager:
    """Provide the in-memory ZIP bundle packager."""
    return InMemoryZipPackager()


BundlePackagerDependency = Annotated[BundlePackager, Depends(get_bundle_packager)]


def get_generate_study_bundle_use_case(
    audio_synthesizer: AudioSynthesizerDependency,
    pdf_renderer: PdfRendererDependency,
    bundle_packager: BundlePackagerDependency,
) -> GenerateStudyBundleUseCase:
    """Provide the stateless bundle generation use case."""
    return GenerateStudyBundleUseCase(
        audio_synthesizer=audio_synthesizer,
        pdf_renderer=pdf_renderer,
        bundle_packager=bundle_packager,
    )
