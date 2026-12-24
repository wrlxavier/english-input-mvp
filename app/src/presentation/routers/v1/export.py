"""Export API routes for progress CSV, Anki TSV, and session ZIP bundles."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse, Response

from application import ExportDataUseCase, ExportResult
from domain import (
    AnkiCandidate,
    InvalidSessionIdError,
    SessionId,
    SessionNotFoundError,
)
from presentation.dependencies import get_export_data_use_case
from presentation.schemas.sessions import AnkiCandidateSchema

router = APIRouter(prefix="/export", tags=["export"])

ExportDataUseCaseDependency = Annotated[
    ExportDataUseCase,
    Depends(get_export_data_use_case),
]


def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    detail: str,
) -> JSONResponse:
    request.state.error_code = code
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "detail": detail},
    )


def _attachment_response(result: ExportResult) -> Response:
    return Response(
        content=result.content,
        media_type=result.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "Content-Length": str(len(result.content)),
        },
    )


@router.get("/progress.csv")
def export_progress_csv(
    use_case: ExportDataUseCaseDependency,
) -> Response:
    """Download the cumulative study progress log as UTF-8 CSV."""
    return _attachment_response(use_case.export_progress_csv())


@router.post("/anki.tsv")
def export_anki_tsv(
    request: Request,
    cards: list[AnkiCandidateSchema],
    use_case: ExportDataUseCaseDependency,
) -> Response:
    """Convert a standalone array of cloze cards into downloadable Anki TSV."""
    try:
        candidates = tuple(
            AnkiCandidate(
                cloze_sentence=card.cloze_sentence,
                target_chunk=card.target_chunk,
                contextual_meaning=card.contextual_meaning,
            )
            for card in cards
        )
    except ValueError as error:
        return _error_response(
            request,
            status_code=422,
            code="DOMAIN_VALIDATION_ERROR",
            detail=str(error),
        )

    return _attachment_response(use_case.export_anki_tsv(candidates))


@router.get("/sessions/{session_id}/bundle.zip")
def export_session_bundle_zip(
    request: Request,
    session_id: str,
    use_case: ExportDataUseCaseDependency,
) -> Response:
    """Download a portable ZIP containing session JSON, notes, and optional audio."""
    try:
        validated_id = SessionId.from_string(session_id)
        result = use_case.export_session_zip(validated_id)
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

    return _attachment_response(result)
