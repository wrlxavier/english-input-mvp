"""Pydantic schemas for stateless exposure history compilation."""

from pydantic import BaseModel, ConfigDict, Field

from domain import (
    EXPOSURE_SCHEMA_VERSION,
    ExposureRecord,
    ExposureStatus,
    MaterialFormat,
    MetadataSource,
)


class ExposureRecordSchema(BaseModel):
    """Validated individual exposure JSON record stored by the browser/scripts."""

    model_config = ConfigDict(extra="ignore")

    schema_version: int = Field(default=EXPOSURE_SCHEMA_VERSION, ge=1)
    session_id: str = Field(min_length=1)
    date: str = Field(min_length=1)
    created_at: str = Field(min_length=1)
    exposure_status: ExposureStatus = "generated"
    topic: str = Field(min_length=1)
    target_level: str = Field(min_length=1)
    format: MaterialFormat
    speakers_count: int = Field(ge=1)
    turns_count: int = Field(ge=1)
    noticing_focus: str | None = None
    keywords: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    structures: list[str] = Field(default_factory=list)
    vocabulary: list[str] = Field(default_factory=list)
    pedagogical_notes: str | None = None
    metadata_source: MetadataSource = "fallback"

    def to_domain(self) -> ExposureRecord:
        """Convert this validated schema into a pure domain record."""
        return ExposureRecord(
            schema_version=self.schema_version,
            session_id=self.session_id,
            date=self.date,
            created_at=self.created_at,
            exposure_status=self.exposure_status,
            topic=self.topic,
            target_level=self.target_level,
            format=self.format,
            speakers_count=self.speakers_count,
            turns_count=self.turns_count,
            noticing_focus=self.noticing_focus,
            keywords=tuple(self.keywords),
            tags=tuple(self.tags),
            structures=tuple(self.structures),
            vocabulary=tuple(self.vocabulary),
            pedagogical_notes=self.pedagogical_notes,
            metadata_source=self.metadata_source,
        )
