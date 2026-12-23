"""Export API routes for progress CSV, Anki TSV, and session ZIP bundles."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse, Response

from application import ExportDataUseCase, ExportResult
from domain import InvalidSessionIdError, SessionId, SessionNotFoundError
from presentation.dependencies import get_export_data_use_case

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


@router.get("/sessions/{session_id}/anki.tsv")
def export_session_anki_tsv(
    request: Request,
    session_id: str,
    use_case: ExportDataUseCaseDependency,
) -> Response:
    """Download a session's cloze cards as UTF-8 tab-separated values for Anki."""
    try:
        validated_id = SessionId.from_string(session_id)
        result = use_case.export_anki_tsv(validated_id)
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
