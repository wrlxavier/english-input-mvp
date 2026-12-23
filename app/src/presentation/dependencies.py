"""Shared dependency wiring for FastAPI routes."""

from typing import Annotated

from fastapi import Depends

from application import (
    AnkiExporter,
    AudioStorage,
    Clock,
    ExportDataUseCase,
    GetSessionUseCase,
    ImportSessionUseCase,
    ListSessionsUseCase,
    LogProgressUseCase,
    ProgressLogRepository,
    SaveRecallNoteUseCase,
    SessionRepository,
    SessionZipExporter,
)
from infrastructure.config.settings import Settings, get_settings
from infrastructure.storage import (
    AnkiTsvExporter,
    CsvProgressRepository,
    FileSystemAudioStorage,
    FileSystemSessionRepository,
    SystemClock,
    ZipSessionExporter,
)


def get_app_settings() -> Settings:
    """Return runtime application settings."""
    return get_settings()


SettingsDependency = Annotated[Settings, Depends(get_app_settings)]


def get_clock() -> Clock:
    """Return the system UTC clock adapter."""
    return SystemClock()


ClockDependency = Annotated[Clock, Depends(get_clock)]


def get_session_repository(settings: SettingsDependency) -> SessionRepository:
    """Provide the filesystem-backed session repository."""
    return FileSystemSessionRepository(settings.study_data_dir)


SessionRepositoryDependency = Annotated[
    SessionRepository,
    Depends(get_session_repository),
]


def get_progress_repository(settings: SettingsDependency) -> ProgressLogRepository:
    """Provide the CSV-backed progress log repository."""
    return CsvProgressRepository(settings.study_data_dir)


ProgressRepositoryDependency = Annotated[
    ProgressLogRepository,
    Depends(get_progress_repository),
]


def get_audio_storage(settings: SettingsDependency) -> AudioStorage:
    """Provide the filesystem-backed session audio storage adapter."""
    return FileSystemAudioStorage(settings.study_data_dir)


AudioStorageDependency = Annotated[AudioStorage, Depends(get_audio_storage)]


def get_anki_exporter() -> AnkiExporter:
    """Provide the Anki TSV/CSV exporter adapter."""
    return AnkiTsvExporter()


AnkiExporterDependency = Annotated[AnkiExporter, Depends(get_anki_exporter)]


def get_zip_exporter() -> SessionZipExporter:
    """Provide the portable session ZIP exporter adapter."""
    return ZipSessionExporter()


ZipExporterDependency = Annotated[SessionZipExporter, Depends(get_zip_exporter)]


def get_import_session_use_case(
    session_repository: SessionRepositoryDependency,
    audio_storage: AudioStorageDependency,
    clock: ClockDependency,
) -> ImportSessionUseCase:
    """Provide the import-session use case with runtime storage wiring."""
    return ImportSessionUseCase(
        session_repository=session_repository,
        audio_storage=audio_storage,
        clock=clock,
    )


def get_list_sessions_use_case(
    session_repository: SessionRepositoryDependency,
) -> ListSessionsUseCase:
    """Provide the list-sessions use case."""
    return ListSessionsUseCase(session_repository=session_repository)


def get_get_session_use_case(
    session_repository: SessionRepositoryDependency,
) -> GetSessionUseCase:
    """Provide the get-session use case."""
    return GetSessionUseCase(session_repository=session_repository)


def get_save_recall_note_use_case(
    session_repository: SessionRepositoryDependency,
    clock: ClockDependency,
) -> SaveRecallNoteUseCase:
    """Provide the save-recall-note use case."""
    return SaveRecallNoteUseCase(
        session_repository=session_repository,
        clock=clock,
    )


def get_log_progress_use_case(
    session_repository: SessionRepositoryDependency,
    progress_repository: ProgressRepositoryDependency,
    clock: ClockDependency,
) -> LogProgressUseCase:
    """Provide the log-progress use case."""
    return LogProgressUseCase(
        session_repository=session_repository,
        progress_repository=progress_repository,
        clock=clock,
    )


def get_export_data_use_case(
    session_repository: SessionRepositoryDependency,
    progress_repository: ProgressRepositoryDependency,
    audio_storage: AudioStorageDependency,
    anki_exporter: AnkiExporterDependency,
    zip_exporter: ZipExporterDependency,
) -> ExportDataUseCase:
    """Provide the export-data use case with all repository and export adapters."""
    return ExportDataUseCase(
        session_repository=session_repository,
        progress_repository=progress_repository,
        audio_storage=audio_storage,
        anki_exporter=anki_exporter,
        zip_exporter=zip_exporter,
    )
