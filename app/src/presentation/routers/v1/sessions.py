"""Study session API routes for API v1."""

from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import ValidationError

from application import (
    AudioStorage,
    AudioUpload,
    GetSessionUseCase,
    ImportSessionCommand,
    ImportSessionUseCase,
    ListSessionsUseCase,
    LogProgressCommand,
    LogProgressUseCase,
    SaveRecallNoteCommand,
    SaveRecallNoteUseCase,
)
from domain import (
    AnkiCandidate,
    DialogueTurn,
    DuplicateSessionError,
    InvalidAudioExtensionError,
    InvalidSessionIdError,
    InvalidShadowingScoreError,
    ProgressEntry,
    RecallNote,
    SessionId,
    SessionNotFoundError,
    StudySession,
)
from presentation.dependencies import (
    get_audio_storage,
    get_get_session_use_case,
    get_import_session_use_case,
    get_list_sessions_use_case,
    get_log_progress_use_case,
    get_save_recall_note_use_case,
)
from presentation.parsing import parse_json_object
from presentation.schemas.sessions import (
    AnkiCandidateSchema,
    DialogueTurnSchema,
    ImportSessionPayloadSchema,
    LogProgressRequestSchema,
    ProgressEntryResponseSchema,
    RecallNoteResponseSchema,
    SaveRecallNoteRequestSchema,
    SessionDetailResponseSchema,
    SessionSummaryResponseSchema,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])

_AUDIO_CHUNK_SIZE = 65_536
_AUDIO_MEDIA_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
}

ImportSessionUseCaseDependency = Annotated[
    ImportSessionUseCase,
    Depends(get_import_session_use_case),
]
ListSessionsUseCaseDependency = Annotated[
    ListSessionsUseCase,
    Depends(get_list_sessions_use_case),
]
GetSessionUseCaseDependency = Annotated[
    GetSessionUseCase,
    Depends(get_get_session_use_case),
]
SaveRecallNoteUseCaseDependency = Annotated[
    SaveRecallNoteUseCase,
    Depends(get_save_recall_note_use_case),
]
LogProgressUseCaseDependency = Annotated[
    LogProgressUseCase,
    Depends(get_log_progress_use_case),
]
AudioStorageDependency = Annotated[
    AudioStorage,
    Depends(get_audio_storage),
]


def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    detail: str,
    errors: list[dict[str, str]] | None = None,
) -> JSONResponse:
    request.state.error_code = code
    body: dict[str, object] = {"code": code, "detail": detail}
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(status_code=status_code, content=body)


def _format_validation_errors(error: ValidationError) -> list[dict[str, str]]:
    return [
        {
            "field": ".".join(str(part) for part in item["loc"]),
            "message": item["msg"],
            "type": item["type"],
        }
        for item in error.errors()
    ]


def _to_session_summary(session: StudySession) -> SessionSummaryResponseSchema:
    return SessionSummaryResponseSchema(
        session_id=session.session_id.value,
        topic=session.topic,
        target_level=session.target_level,
        noticing_focus=session.noticing_focus,
        turn_count=len(session.turns),
        anki_candidate_count=len(session.anki_candidates),
        has_audio=session.has_audio,
        created_at=session.created_at,
    )


def _to_session_detail(session: StudySession) -> SessionDetailResponseSchema:
    return SessionDetailResponseSchema(
        session_id=session.session_id.value,
        topic=session.topic,
        target_level=session.target_level,
        noticing_focus=session.noticing_focus,
        turns=[
            DialogueTurnSchema(
                order=turn.order,
                speaker=turn.speaker,
                tone_emotion=turn.tone_emotion,
                pace=turn.pace,
                text=turn.text,
                slash_reading=turn.slash_reading,
                cloze_text=turn.cloze_text,
                voice_profile=turn.voice_profile,
                start_sec=turn.start_sec,
                end_sec=turn.end_sec,
            )
            for turn in session.turns
        ],
        speaking_prompt=session.speaking_prompt,
        writing_prompt=session.writing_prompt,
        wcf_focus=session.wcf_focus,
        anki_candidates=[
            AnkiCandidateSchema(
                front_sentence=candidate.front_sentence,
                target_chunk=candidate.target_chunk,
                pronunciation_ipa=candidate.pronunciation_ipa,
                synonyms=candidate.synonyms,
                usage_explanation=candidate.usage_explanation,
                audio_turn_order=candidate.audio_turn_order,
            )
            for candidate in session.anki_candidates
        ],
        has_audio=session.has_audio,
        created_at=session.created_at,
    )


def _to_recall_response(note: RecallNote) -> RecallNoteResponseSchema:
    return RecallNoteResponseSchema(
        session_id=note.session_id.value,
        content=note.content,
        updated_at=note.updated_at,
    )


def _to_progress_response(entry: ProgressEntry) -> ProgressEntryResponseSchema:
    return ProgressEntryResponseSchema(
        date=entry.date,
        session_id=entry.session_id.value,
        topic=entry.topic,
        structures_seen=entry.structures_seen,
        listening_gaps=entry.listening_gaps,
        speaking_errors=entry.speaking_errors,
        writing_errors=entry.writing_errors,
        wcf_focus=entry.wcf_focus,
        shadowing_pct=entry.shadowing_pct,
        notes=entry.notes,
    )


def _audio_media_type(filename: str) -> str:
    return _AUDIO_MEDIA_TYPES.get(
        Path(filename).suffix.lower(),
        "application/octet-stream",
    )


def _parse_byte_range(range_header: str, total_size: int) -> tuple[int, int] | None:
    """Parse a single HTTP ``Range: bytes=...`` header value."""
    if total_size <= 0:
        return None

    if not range_header.startswith("bytes="):
        return None

    range_spec = range_header[len("bytes=") :].strip()
    if "," in range_spec or "-" not in range_spec:
        return None

    start_raw, end_raw = range_spec.split("-", maxsplit=1)
    start_raw = start_raw.strip()
    end_raw = end_raw.strip()

    try:
        if not start_raw and not end_raw:
            return None
        if not start_raw:
            suffix_length = int(end_raw)
            if suffix_length <= 0:
                return None
            start = max(total_size - suffix_length, 0)
            return (start, total_size - 1)

        start = int(start_raw)
        end = total_size - 1 if not end_raw else int(end_raw)
    except ValueError:
        return None

    if start < 0 or end < start or start >= total_size:
        return None

    return (start, min(end, total_size - 1))


def _iter_bytes(data: bytes, start: int, end: int) -> Iterator[bytes]:
    offset = start
    while offset <= end:
        chunk_end = min(offset + _AUDIO_CHUNK_SIZE, end + 1)
        yield data[offset:chunk_end]
        offset = chunk_end


@router.post(
    "",
    response_model=SessionDetailResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
async def import_session(
    request: Request,
    use_case: ImportSessionUseCaseDependency,
    payload_json: Annotated[str, Form(...)],
    audio_file: Annotated[UploadFile | None, File()] = None,
) -> SessionDetailResponseSchema | JSONResponse:
    """Import a new study session from JSON text and an optional audio upload."""
    try:
        raw_payload = parse_json_object(payload_json)
    except ValueError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_JSON",
            detail=str(error),
        )

    try:
        parsed = ImportSessionPayloadSchema.model_validate(raw_payload)
    except ValidationError as error:
        return _error_response(
            request,
            status_code=422,
            code="VALIDATION_ERROR",
            detail="Session payload validation failed.",
            errors=_format_validation_errors(error),
        )

    audio_upload: AudioUpload | None = None
    if audio_file is not None and audio_file.filename:
        audio_bytes = await audio_file.read()
        if not audio_bytes:
            return _error_response(
                request,
                status_code=status.HTTP_400_BAD_REQUEST,
                code="EMPTY_AUDIO_FILE",
                detail="Uploaded audio file must not be empty.",
            )
        audio_upload = AudioUpload(filename=audio_file.filename, content=audio_bytes)

    try:
        session_id = (
            SessionId.from_string(parsed.session_id)
            if parsed.session_id is not None
            else None
        )
        turns = tuple(
            DialogueTurn(
                order=turn.order,
                speaker=turn.speaker,
                tone_emotion=turn.tone_emotion,
                pace=turn.pace,
                text=turn.text,
                slash_reading=turn.slash_reading,
                cloze_text=turn.cloze_text,
                voice_profile=turn.voice_profile,
                start_sec=turn.start_sec,
                end_sec=turn.end_sec,
            )
            for turn in parsed.turns
        )
        candidates = tuple(
            AnkiCandidate(
                front_sentence=candidate.front_sentence,
                target_chunk=candidate.target_chunk,
                pronunciation_ipa=candidate.pronunciation_ipa,
                synonyms=candidate.synonyms,
                usage_explanation=candidate.usage_explanation,
                audio_turn_order=candidate.audio_turn_order,
            )
            for candidate in parsed.anki_candidates
        )
        session = use_case.execute(
            ImportSessionCommand(
                session_id=session_id,
                topic=parsed.topic,
                target_level=parsed.target_level,
                noticing_focus=parsed.noticing_focus,
                turns=turns,
                speaking_prompt=parsed.speaking_prompt,
                writing_prompt=parsed.writing_prompt,
                wcf_focus=parsed.wcf_focus,
                anki_candidates=candidates,
                audio=audio_upload,
            )
        )
    except InvalidSessionIdError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_SESSION_ID",
            detail=str(error),
        )
    except InvalidAudioExtensionError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_AUDIO_EXTENSION",
            detail=str(error),
        )
    except DuplicateSessionError as error:
        return _error_response(
            request,
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_SESSION",
            detail=str(error),
        )
    except ValueError as error:
        return _error_response(
            request,
            status_code=422,
            code="DOMAIN_VALIDATION_ERROR",
            detail=str(error),
        )

    return _to_session_detail(session)


@router.get("", response_model=list[SessionSummaryResponseSchema])
def list_sessions(
    use_case: ListSessionsUseCaseDependency,
) -> list[SessionSummaryResponseSchema]:
    """Return summary metadata for all imported study sessions."""
    return [_to_session_summary(session) for session in use_case.execute()]


@router.get("/{session_id}", response_model=SessionDetailResponseSchema)
def get_session(
    request: Request,
    session_id: str,
    use_case: GetSessionUseCaseDependency,
) -> SessionDetailResponseSchema | JSONResponse:
    """Return full details for a single study session."""
    try:
        validated_id = SessionId.from_string(session_id)
        session = use_case.execute(validated_id)
    except InvalidSessionIdError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_SESSION_ID",
            detail=str(error),
        )
    except SessionNotFoundError as error:
        return _error_response(
            request,
            status_code=status.HTTP_404_NOT_FOUND,
            code="SESSION_NOT_FOUND",
            detail=str(error),
        )

    return _to_session_detail(session)


@router.get("/{session_id}/audio")
def stream_session_audio(
    request: Request,
    session_id: str,
    get_session_use_case: GetSessionUseCaseDependency,
    audio_storage: AudioStorageDependency,
) -> Response:
    """Stream session audio with ``Accept-Ranges`` byte-seeking support."""
    try:
        validated_id = SessionId.from_string(session_id)
        get_session_use_case.execute(validated_id)
    except InvalidSessionIdError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_SESSION_ID",
            detail=str(error),
        )
    except SessionNotFoundError as error:
        return _error_response(
            request,
            status_code=status.HTTP_404_NOT_FOUND,
            code="SESSION_NOT_FOUND",
            detail=str(error),
        )

    stored_audio = audio_storage.get(validated_id)
    if stored_audio is None:
        return _error_response(
            request,
            status_code=status.HTTP_404_NOT_FOUND,
            code="AUDIO_NOT_FOUND",
            detail=f"Audio for session '{validated_id.value}' was not found.",
        )

    total_size = len(stored_audio.content)
    media_type = _audio_media_type(stored_audio.filename)
    range_header = request.headers.get("range")

    if range_header is None:
        return StreamingResponse(
            _iter_bytes(stored_audio.content, 0, total_size - 1)
            if total_size > 0
            else iter(()),
            status_code=status.HTTP_200_OK,
            media_type=media_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(total_size),
            },
        )

    byte_range = _parse_byte_range(range_header, total_size)
    if byte_range is None:
        request.state.error_code = "RANGE_NOT_SATISFIABLE"
        return Response(
            status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Range": f"bytes */{total_size}",
            },
        )

    start, end = byte_range
    return StreamingResponse(
        _iter_bytes(stored_audio.content, start, end),
        status_code=status.HTTP_206_PARTIAL_CONTENT,
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Range": f"bytes {start}-{end}/{total_size}",
            "Content-Length": str(end - start + 1),
        },
    )


@router.post("/{session_id}/recall", response_model=RecallNoteResponseSchema)
def save_recall_note(
    request: Request,
    session_id: str,
    payload: SaveRecallNoteRequestSchema,
    use_case: SaveRecallNoteUseCaseDependency,
) -> RecallNoteResponseSchema | JSONResponse:
    """Save closed-book free recall markdown notes for an existing session."""
    try:
        validated_id = SessionId.from_string(session_id)
        note = use_case.execute(
            SaveRecallNoteCommand(
                session_id=validated_id,
                content=payload.content,
            )
        )
    except InvalidSessionIdError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_SESSION_ID",
            detail=str(error),
        )
    except SessionNotFoundError as error:
        return _error_response(
            request,
            status_code=status.HTTP_404_NOT_FOUND,
            code="SESSION_NOT_FOUND",
            detail=str(error),
        )

    return _to_recall_response(note)


@router.post(
    "/{session_id}/log",
    response_model=ProgressEntryResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
def log_progress(
    request: Request,
    session_id: str,
    payload: LogProgressRequestSchema,
    use_case: LogProgressUseCaseDependency,
) -> ProgressEntryResponseSchema | JSONResponse:
    """Append an end-of-session progress row to ``progress.csv``."""
    try:
        validated_id = SessionId.from_string(session_id)
        entry = use_case.execute(
            LogProgressCommand(
                session_id=validated_id,
                shadowing_pct=payload.shadowing_pct,
                entry_date=payload.entry_date,
                topic=payload.topic,
                structures_seen=payload.structures_seen,
                listening_gaps=payload.listening_gaps,
                speaking_errors=payload.speaking_errors,
                writing_errors=payload.writing_errors,
                wcf_focus=payload.wcf_focus,
                notes=payload.notes,
            )
        )
    except InvalidSessionIdError as error:
        return _error_response(
            request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_SESSION_ID",
            detail=str(error),
        )
    except SessionNotFoundError as error:
        return _error_response(
            request,
            status_code=status.HTTP_404_NOT_FOUND,
            code="SESSION_NOT_FOUND",
            detail=str(error),
        )
    except InvalidShadowingScoreError as error:
        return _error_response(
            request,
            status_code=422,
            code="INVALID_SHADOWING_SCORE",
            detail=str(error),
        )
    except ValueError as error:
        return _error_response(
            request,
            status_code=422,
            code="DOMAIN_VALIDATION_ERROR",
            detail=str(error),
        )

    return _to_progress_response(entry)
