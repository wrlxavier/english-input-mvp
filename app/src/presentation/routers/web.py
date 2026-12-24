"""Server-rendered HTML routes for the active study web interface."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from application import GetSessionUseCase, ListSessionsUseCase, SessionRepository
from domain import InvalidSessionIdError, SessionId, SessionNotFoundError
from presentation.dependencies import (
    get_get_session_use_case,
    get_list_sessions_use_case,
    get_session_repository,
)
from presentation.formatting import (
    extract_cloze_answers,
    parse_cloze_segments,
    split_slash_chunks,
)
from presentation.prompt_templates import load_prompt_templates

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"], include_in_schema=False)

ListSessionsUseCaseDependency = Annotated[
    ListSessionsUseCase,
    Depends(get_list_sessions_use_case),
]
GetSessionUseCaseDependency = Annotated[
    GetSessionUseCase,
    Depends(get_get_session_use_case),
]
SessionRepositoryDependency = Annotated[
    SessionRepository,
    Depends(get_session_repository),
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


@router.get("/prompts", response_class=HTMLResponse)
def prompt_builder_page(request: Request) -> Response:
    """Render the client-side prompt builder reusing repository prompt templates."""
    prompt_templates = load_prompt_templates()
    return templates.TemplateResponse(
        request=request,
        name="prompts.html",
        context={
            "active_nav": "prompts",
            "prompt_builder_payload": {
                "weekly_session": prompt_templates.weekly_session,
                "anki_cards": prompt_templates.anki_cards,
                "default_speaker_slots": (
                    "Two speakers: speaker 1 -> voice_slot_A, speaker 2 -> voice_slot_B"
                ),
            },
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


@router.get("/study/{session_id}", response_class=HTMLResponse)
def study_session_page(
    request: Request,
    session_id: str,
    use_case: GetSessionUseCaseDependency,
    session_repository: SessionRepositoryDependency,
    imported: int = 0,
) -> Response:
    """Render the 5-step shadowing and active reading workspace for a session."""
    try:
        validated_id = SessionId.from_string(session_id)
        session = use_case.execute(validated_id)
    except InvalidSessionIdError:
        request.state.error_code = "INVALID_SESSION_ID"
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            status_code=status.HTTP_400_BAD_REQUEST,
            context={
                "active_nav": "sessions",
                "status_code": status.HTTP_400_BAD_REQUEST,
                "title": "Invalid session ID",
                "message": f"'{session_id}' is not a valid session identifier.",
            },
        )
    except SessionNotFoundError:
        request.state.error_code = "SESSION_NOT_FOUND"
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={
                "active_nav": "sessions",
                "status_code": status.HTTP_404_NOT_FOUND,
                "title": "Session not found",
                "message": f"No study session exists with ID '{session_id}'.",
            },
        )

    ordered_turns = sorted(session.turns, key=lambda turn: turn.order)
    turn_views = [
        {
            "order": turn.order,
            "speaker": turn.speaker,
            "tone_emotion": turn.tone_emotion,
            "pace": turn.pace,
            "text": turn.text,
            "cloze_text": turn.cloze_text,
            "cloze_segments": parse_cloze_segments(turn.cloze_text),
            "slash_chunks": split_slash_chunks(turn.slash_reading),
        }
        for turn in ordered_turns
    ]
    client_turns = [
        {
            "order": turn.order,
            "speaker": turn.speaker,
            "tone_emotion": turn.tone_emotion,
            "text": turn.text,
            "cloze_text": turn.cloze_text,
            "answers": list(extract_cloze_answers(turn.cloze_text)),
        }
        for turn in ordered_turns
    ]

    recall_note = session_repository.get_recall_note(validated_id)
    saved_recall = recall_note.content if recall_note is not None else ""

    return templates.TemplateResponse(
        request=request,
        name="study.html",
        context={
            "active_nav": "sessions",
            "session": session,
            "turn_views": turn_views,
            "saved_recall": saved_recall,
            "client_payload": {
                "session_id": session.session_id.value,
                "topic": session.topic,
                "target_level": session.target_level,
                "noticing_focus": session.noticing_focus,
                "wcf_focus": session.wcf_focus,
                "has_audio": session.has_audio,
                "turns": client_turns,
            },
            "just_imported": bool(imported),
        },
    )
