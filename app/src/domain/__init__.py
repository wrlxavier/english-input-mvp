"""Domain layer: pure entities, invariants, and domain errors.

This layer must remain framework-independent and rely only on the Python
standard library. It must not import FastAPI, Starlette, Pydantic, HTTP clients,
or outer architecture layers.
"""

from domain.audio_tags import contains_audio_tags, strip_audio_tags
from domain.errors import DomainError, InvalidStudyMaterialError
from domain.exposure import (
    EXPOSURE_SCHEMA_VERSION,
    VALID_EXPOSURE_STATUSES,
    VALID_MATERIAL_FORMATS,
    VALID_METADATA_SOURCES,
    ExposureMetadata,
    ExposureRecord,
    ExposureStatus,
    MaterialFormat,
    MetadataSource,
    build_exposure_record,
    compile_exposure_history_markdown,
    extract_cloze_targets,
)
from domain.material import DialogueTurn, StudyMaterial

__all__ = [
    "DialogueTurn",
    "DomainError",
    "EXPOSURE_SCHEMA_VERSION",
    "ExposureMetadata",
    "ExposureRecord",
    "ExposureStatus",
    "InvalidStudyMaterialError",
    "MaterialFormat",
    "MetadataSource",
    "StudyMaterial",
    "VALID_EXPOSURE_STATUSES",
    "VALID_MATERIAL_FORMATS",
    "VALID_METADATA_SOURCES",
    "build_exposure_record",
    "compile_exposure_history_markdown",
    "contains_audio_tags",
    "extract_cloze_targets",
    "strip_audio_tags",
]
