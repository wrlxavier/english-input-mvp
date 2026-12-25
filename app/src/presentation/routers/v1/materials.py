"""Stateless study material bundle generation API routes."""

import json
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from application import (
    AudioConfigurationError,
    AudioSynthesisError,
    BundleArtifactsInput,
    GenerateStudyBundleUseCase,
)
from presentation.dependencies import get_generate_study_bundle_use_case
from presentation.parsing import parse_json_object
from presentation.schemas.materials import StudyMaterialPayloadSchema

router = APIRouter(prefix="/materials", tags=["materials"])

GenerateBundleUseCaseDependency = Annotated[
    GenerateStudyBundleUseCase,
    Depends(get_generate_study_bundle_use_case),
]


@dataclass(frozen=True, slots=True)
class _ParsedRequest:
    raw_payload: dict[str, Any]
    prompt_options: dict[str, Any] | None
    generated_prompt: str | None


def _format_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    """Convert Pydantic validation errors into concise client-facing entries."""
    formatted: list[dict[str, str]] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()))
        formatted.append({"field": loc, "message": str(err.get("msg", "Invalid"))})
    return formatted


def _parse_optional_prompt_options(raw_value: object) -> dict[str, Any] | None:
    """Parse optional prompt options provided as a dict or JSON object string."""
    if raw_value is None:
        return None
    if isinstance(raw_value, dict):
        return raw_value
    if isinstance(raw_value, str):
        if not raw_value.strip():
            return None
        try:
            return parse_json_object(raw_value)
        except ValueError as error:
            raise ValueError(f"Invalid 'prompt_options_json': {error}") from error
    raise ValueError("Field 'prompt_options_json' must be a JSON object or string.")


def _parse_optional_prompt_text(raw_value: object) -> str | None:
    """Normalize an optional generated prompt text field."""
    if raw_value is None:
        return None
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        return stripped or None
    raise ValueError("Field 'generated_prompt' must be a string.")


async def _extract_request(request: Request) -> _ParsedRequest:
    """Extract material JSON and optional workflow artifacts from the request."""
    content_type = request.headers.get("content-type", "").lower()

    if (
        "application/x-www-form-urlencoded" in content_type
        or "multipart/form-data" in content_type
    ):
        form = await request.form()
        raw_field = form.get("payload_json")
        if not isinstance(raw_field, str):
            raise ValueError("Missing required form field 'payload_json'.")
        return _ParsedRequest(
            raw_payload=parse_json_object(raw_field),
            prompt_options=_parse_optional_prompt_options(
                form.get("prompt_options_json")
            ),
            generated_prompt=_parse_optional_prompt_text(form.get("generated_prompt")),
        )

    raw_body = await request.body()
    if not raw_body.strip():
        raise ValueError("JSON payload must not be empty.")

    try:
        decoded_body: Any = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Malformed JSON payload: {error}.") from error

    if not isinstance(decoded_body, dict):
        raise ValueError("JSON payload must be a top-level object.")

    if "payload_json" in decoded_body:
        nested = decoded_body["payload_json"]
        if not isinstance(nested, str):
            raise ValueError("Field 'payload_json' must be a JSON string.")
        return _ParsedRequest(
            raw_payload=parse_json_object(nested),
            prompt_options=_parse_optional_prompt_options(
                decoded_body.get("prompt_options_json")
            ),
            generated_prompt=_parse_optional_prompt_text(
                decoded_body.get("generated_prompt")
            ),
        )

    return _ParsedRequest(
        raw_payload=decoded_body,
        prompt_options=None,
        generated_prompt=None,
    )


@router.post(
    "/generate",
    responses={
        status.HTTP_200_OK: {
            "content": {"application/zip": {}},
            "description": (
                "ZIP archive containing audio.mp3, 01_dictation_cloze.pdf, "
                "02_full_text_slash_reading.pdf, and preserved workflow "
                "assets under artifacts/."
            ),
        },
        status.HTTP_400_BAD_REQUEST: {"description": "Malformed JSON payload."},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Study material schema or domain validation failed."
        },
        status.HTTP_502_BAD_GATEWAY: {
            "description": "Upstream audio synthesis or concatenation failed."
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "ElevenLabs credentials or voice slots are not configured."
        },
    },
)
async def generate_study_material_bundle(
    request: Request,
    use_case: GenerateBundleUseCaseDependency,
) -> Response:
    """Validate study material JSON and return an in-memory ``.zip`` bundle."""
    try:
        parsed_request = await _extract_request(request)
    except ValueError as exc:
        request.state.error_code = "INVALID_JSON"
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"code": "INVALID_JSON", "detail": str(exc)},
        )

    try:
        schema_payload = StudyMaterialPayloadSchema.model_validate(
            parsed_request.raw_payload
        )
    except ValidationError as exc:
        request.state.error_code = "VALIDATION_ERROR"
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "code": "VALIDATION_ERROR",
                "detail": "Invalid study material JSON.",
                "errors": _format_validation_errors(exc),
            },
        )

    material = schema_payload.to_domain()
    artifacts = BundleArtifactsInput(
        prompt_options=parsed_request.prompt_options,
        generated_prompt=parsed_request.generated_prompt,
        material_json=parsed_request.raw_payload,
    )

    try:
        bundle = use_case.execute(material, artifacts=artifacts)
    except AudioConfigurationError as exc:
        request.state.error_code = "AUDIO_CONFIGURATION_ERROR"
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"code": "AUDIO_CONFIGURATION_ERROR", "detail": str(exc)},
        )
    except AudioSynthesisError as exc:
        request.state.error_code = "AUDIO_SYNTHESIS_ERROR"
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"code": "AUDIO_SYNTHESIS_ERROR", "detail": str(exc)},
        )

    return Response(
        content=bundle.content,
        status_code=status.HTTP_200_OK,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{bundle.filename}"',
        },
    )
