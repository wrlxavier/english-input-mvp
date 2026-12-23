"""Server-rendered HTML routes for the active study web interface."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from application import ListSessionsUseCase
from presentation.dependencies import get_list_sessions_use_case

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"], include_in_schema=False)

ListSessionsUseCaseDependency = Annotated[
    ListSessionsUseCase,
    Depends(get_list_sessions_use_case),
]


@router.get("/", response_class=HTMLResponse)
def list_sessions_page(
    request: Request,
    use_case: ListSessionsUseCaseDependency,
) -> Response:
    """Render the study session library and quick export links."""
    sessions = use_case.execute()
    return templates.TemplateResponse(
        request=request,
        name="sessions.html",
        context={
            "active_nav": "sessions",
            "sessions": sessions,
        },
    )


@router.get("/import", response_class=HTMLResponse)
def import_material_page(request: Request) -> Response:
    """Render the form for importing a new study session JSON and optional audio."""
    return templates.TemplateResponse(
        request=request,
        name="import.html",
        context={
            "active_nav": "import",
        },
    )
