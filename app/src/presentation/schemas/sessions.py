"""Pydantic schemas for study session, recall, and progress API routes."""

import datetime as dt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DialogueTurnSchema(BaseModel):
    """Single spoken turn inside a study session dialogue."""

    model_config = ConfigDict(extra="ignore")

    order: int = Field(ge=1)
    speaker: str = Field(min_length=1)
    tone_emotion: str = Field(min_length=1)
    pace: str = Field(min_length=1)
    text: str = Field(min_length=1)
    slash_reading: str = Field(min_length=1)
    cloze_text: str = Field(min_length=1)
    voice_profile: str | None = None
    start_sec: float | None = Field(default=None, ge=0)
    end_sec: float | None = Field(default=None, ge=0)


class AnkiCandidateSchema(BaseModel):
    """Monolingual contextual flashcard payload for Anki Basic TSV export."""

    model_config = ConfigDict(extra="ignore")

    front_sentence: str = Field(min_length=1)
    target_chunk: str = Field(min_length=1)
    pronunciation_ipa: str = Field(min_length=1)
    synonyms: str = ""
    usage_explanation: str = Field(min_length=1)
    audio_turn_order: int | None = Field(default=None, ge=1)


class ImportSessionPayloadSchema(BaseModel):
    """Validated JSON structure accepted by ``POST /api/v1/sessions``."""

    model_config = ConfigDict(extra="ignore")

    session_id: str | None = None
    topic: str = Field(min_length=1)
    target_level: str = Field(min_length=1)
    noticing_focus: str = Field(min_length=1)
    turns: Annotated[list[DialogueTurnSchema], Field(min_length=1)]
    speaking_prompt: str = Field(min_length=1)
    writing_prompt: str = Field(min_length=1)
    wcf_focus: str = Field(min_length=1)
    anki_candidates: list[AnkiCandidateSchema] = Field(default_factory=list)

    @field_validator("session_id", mode="before")
    @classmethod
    def _normalize_optional_session_id(cls, value: object) -> object:
        """Treat blank or whitespace-only session IDs as omitted."""
        if isinstance(value, str) and not value.strip():
            return None
        return value


class SessionSummaryResponseSchema(BaseModel):
    """Compact session representation for ``GET /api/v1/sessions``."""

    session_id: str
    topic: str
    target_level: str
    noticing_focus: str
    turn_count: int
    anki_candidate_count: int
    has_audio: bool
    created_at: dt.datetime


class SessionDetailResponseSchema(BaseModel):
    """Full study session payload returned by session read/create endpoints."""

    session_id: str
    topic: str
    target_level: str
    noticing_focus: str
    turns: list[DialogueTurnSchema]
    speaking_prompt: str
    writing_prompt: str
    wcf_focus: str
    anki_candidates: list[AnkiCandidateSchema]
    has_audio: bool
    created_at: dt.datetime


class SaveRecallNoteRequestSchema(BaseModel):
    """Request body for saving a closed-book free recall markdown note."""

    content: str


class RecallNoteResponseSchema(BaseModel):
    """Response payload confirming a saved recall note."""

    session_id: str
    content: str
    updated_at: dt.datetime | None


class LogProgressRequestSchema(BaseModel):
    """Request body for appending a progress entry to ``progress.csv``."""

    shadowing_pct: int | float = Field(ge=0, le=100)
    entry_date: dt.date | None = None
    topic: str | None = None
    structures_seen: str = ""
    listening_gaps: str = ""
    speaking_errors: str = ""
    writing_errors: str = ""
    wcf_focus: str | None = None
    notes: str = ""


class ProgressEntryResponseSchema(BaseModel):
    """Response payload representing an appended ``progress.csv`` row."""

    date: dt.date
    session_id: str
    topic: str
    structures_seen: str
    listening_gaps: str
    speaking_errors: str
    writing_errors: str
    wcf_focus: str
    shadowing_pct: int | float
    notes: str
