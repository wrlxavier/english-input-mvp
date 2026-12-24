"""Stateless API routes for compiling exposure JSON artifacts into Markdown."""

import json
from typing import Any

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse, Response
from pydantic import TypeAdapter, ValidationError

from domain import compile_exposure_history_markdown
from presentation.schemas.history import ExposureRecordSchema

router = APIRouter(prefix="/history", tags=["history"])

_RECORDS_ADAPTER = TypeAdapter(list[ExposureRecordSchema])


def _format_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    """Convert Pydantic validation errors into concise client-facing entries."""
    return [
        {
            "field": ".".join(str(part) for part in err.get("loc", ())),
            "message": str(err.get("msg", "Invalid")),
        }
        for err in exc.errors()
    ]


@router.post(
    "/compile",
    responses={
        status.HTTP_200_OK: {
            "content": {"text/markdown": {}},
            "description": (
                "Compiled, deduplicated exposure history Markdown file for "
                "manual attachment to an external AI chatbot."
            ),
        },
        status.HTTP_400_BAD_REQUEST: {"description": "Malformed JSON payload."},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "One or more exposure JSON records failed validation."
        },
    },
)
async def compile_exposure_history(request: Request) -> Response:
    """Compile a JSON array (or ``{"records": [...]}``) into Markdown.

    The endpoint is strictly stateless: no exposure records are persisted on
    the server. Records originate from browser IndexedDB or external scripts
    consolidating ``artifacts/exposure.json`` files.
    """
    raw_body = await request.body()
    if not raw_body.strip():
        request.state.error_code = "INVALID_JSON"
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "code": "INVALID_JSON",
                "detail": "JSON payload must not be empty.",
            },
        )

    try:
        decoded: Any = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        request.state.error_code = "INVALID_JSON"
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "code": "INVALID_JSON",
                "detail": f"Malformed JSON payload: {error}.",
            },
        )

    if isinstance(decoded, dict) and "records" in decoded:
        raw_records = decoded["records"]
    elif isinstance(decoded, list):
        raw_records = decoded
    else:
        request.state.error_code = "INVALID_JSON"
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "code": "INVALID_JSON",
                "detail": (
                    "Payload must be a JSON array of exposure records or an "
                    "object containing a 'records' array."
                ),
            },
        )

    try:
        parsed_records = _RECORDS_ADAPTER.validate_python(raw_records)
    except ValidationError as exc:
        request.state.error_code = "VALIDATION_ERROR"
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "code": "VALIDATION_ERROR",
                "detail": "Invalid exposure history records.",
                "errors": _format_validation_errors(exc),
            },
        )

    domain_records = [item.to_domain() for item in parsed_records]
    markdown = compile_exposure_history_markdown(domain_records)
    return Response(
        content=markdown.encode("utf-8"),
        status_code=status.HTTP_200_OK,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="exposure_history.md"',
        },
    )
