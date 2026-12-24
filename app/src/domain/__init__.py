"""Domain layer: pure entities, invariants, and domain errors.

This layer must remain framework-independent and rely only on the Python
standard library. It must not import FastAPI, Starlette, Pydantic, HTTP clients,
or outer architecture layers.
"""

from domain.audio_tags import contains_audio_tags, strip_audio_tags
from domain.errors import DomainError, InvalidStudyMaterialError
from domain.material import DialogueTurn, StudyMaterial

__all__ = [
    "DialogueTurn",
    "DomainError",
    "InvalidStudyMaterialError",
    "StudyMaterial",
    "contains_audio_tags",
    "strip_audio_tags",
]
