"""Server-rendered HTML route for the stateless Prompt Builder & ZIP Generator."""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from presentation.dependencies import SettingsDependency
from presentation.prompt_templates import (
    EXPOSURE_HISTORY_GUIDANCE_BLOCK,
    EXPRESSIVE_AUDIO_DISABLED_INSTRUCTION,
    EXPRESSIVE_AUDIO_ENABLED_INSTRUCTION,
    load_study_material_template,
)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"], include_in_schema=False)


@router.get("/", response_class=HTMLResponse)
def material_generator_page(
    request: Request,
    settings: SettingsDependency,
) -> Response:
    """Render the two-step Prompt Builder and JSON-to-ZIP web interface."""
    template_text = load_study_material_template()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "audio_configured": settings.is_audio_configured,
            "prompt_builder_payload": {
                "template": template_text,
                "default_speakers_count": 2,
                "default_turns_count": 8,
                "default_expressive_audio": True,
                "default_use_exposure_history": False,
                "audio_direction_enabled": EXPRESSIVE_AUDIO_ENABLED_INSTRUCTION,
                "audio_direction_disabled": EXPRESSIVE_AUDIO_DISABLED_INSTRUCTION,
                "history_guidance_enabled": EXPOSURE_HISTORY_GUIDANCE_BLOCK,
            },
        },
    )
