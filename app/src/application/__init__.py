"""Application layer: use cases, ports, and study workflow orchestration.

This layer coordinates domain objects through abstract ports/interfaces and
must not depend on FastAPI, Starlette, Pydantic, HTTP clients, or concrete
infrastructure/presentation implementations.
"""

from application.ports import (
    AnkiExporter,
    AudioStorage,
    Clock,
    ProgressLogRepository,
    SessionRepository,
    SessionZipExporter,
    StoredAudio,
)
from application.use_cases import (
    AudioUpload,
    ExportDataUseCase,
    ExportFormat,
    ExportResult,
    GetSessionUseCase,
    ImportSessionCommand,
    ImportSessionUseCase,
    ListSessionsUseCase,
    LogProgressCommand,
    LogProgressUseCase,
    SaveRecallNoteCommand,
    SaveRecallNoteUseCase,
)

__all__ = [
    "AnkiExporter",
    "AudioStorage",
    "AudioUpload",
    "Clock",
    "ExportDataUseCase",
    "ExportFormat",
    "ExportResult",
    "GetSessionUseCase",
    "ImportSessionCommand",
    "ImportSessionUseCase",
    "ListSessionsUseCase",
    "LogProgressCommand",
    "LogProgressUseCase",
    "ProgressLogRepository",
    "SaveRecallNoteCommand",
    "SaveRecallNoteUseCase",
    "SessionRepository",
    "SessionZipExporter",
    "StoredAudio",
]
