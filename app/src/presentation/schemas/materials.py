"""Pydantic schemas for stateless study material bundle generation."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from domain import DialogueTurn, StudyMaterial


class DialogueTurnSchema(BaseModel):
    """Single spoken turn inside a monologue or multi-speaker study material."""

    model_config = ConfigDict(extra="ignore")

    order: int = Field(ge=1)
    speaker: str = Field(min_length=1)
    text: str = Field(min_length=1)
    slash_reading: str = Field(min_length=1)
    cloze_text: str = Field(min_length=1)
    tone_emotion: str | None = None
    pace: str | None = None
    voice_profile: str | None = None
    tts_text: str | None = None

    def to_domain(self) -> DialogueTurn:
        """Convert this validated schema into a pure domain entity."""
        return DialogueTurn(
            order=self.order,
            speaker=self.speaker,
            text=self.text,
            slash_reading=self.slash_reading,
            cloze_text=self.cloze_text,
            tone_emotion=self.tone_emotion,
            pace=self.pace,
            voice_profile=self.voice_profile,
            tts_text=self.tts_text,
        )


class StudyMaterialPayloadSchema(BaseModel):
    """Validated JSON structure accepted by ``POST /api/v1/materials/generate``."""

    model_config = ConfigDict(extra="ignore")

    topic: str = Field(min_length=1)
    target_level: str = Field(min_length=1)
    noticing_focus: str | None = None
    turns: Annotated[list[DialogueTurnSchema], Field(min_length=1)]

    def to_domain(self) -> StudyMaterial:
        """Convert this validated schema into a pure domain aggregate."""
        return StudyMaterial(
            topic=self.topic,
            target_level=self.target_level,
            noticing_focus=self.noticing_focus,
            turns=tuple(turn.to_domain() for turn in self.turns),
        )
