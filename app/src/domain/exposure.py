"""Pure domain models and compiler for English exposure history artifacts."""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final, Literal

from domain._validation import normalize_optional_text, require_non_empty_text
from domain.audio_tags import strip_audio_tags
from domain.errors import InvalidStudyMaterialError

if TYPE_CHECKING:
    from domain.material import StudyMaterial

EXPOSURE_SCHEMA_VERSION: Final[int] = 1
ExposureStatus = Literal["generated", "exposed"]
MaterialFormat = Literal["monologue", "dialogue"]
MetadataSource = Literal["llm", "fallback", "mixed"]

VALID_EXPOSURE_STATUSES: Final[frozenset[str]] = frozenset({"generated", "exposed"})
VALID_MATERIAL_FORMATS: Final[frozenset[str]] = frozenset({"monologue", "dialogue"})
VALID_METADATA_SOURCES: Final[frozenset[str]] = frozenset({"llm", "fallback", "mixed"})

_CLOZE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\{\{c\d+::(.*?)(?:::(.*?))?\}\}",
    re.DOTALL,
)
_WHITESPACE_RE: Final[re.Pattern[str]] = re.compile(r"\s+")


def _clean_phrase(raw: str) -> str:
    """Strip Audio Tags and collapse internal whitespace to single spaces."""
    without_tags = strip_audio_tags(raw)
    return _WHITESPACE_RE.sub(" ", without_tags).strip()


def _deduplicate_terms(items: Iterable[str]) -> tuple[str, ...]:
    """Strip, sanitize, and deduplicate phrases case-insensitively in order."""
    seen: set[str] = set()
    result: list[str] = []
    for raw_item in items:
        cleaned = _clean_phrase(raw_item)
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
    return tuple(result)


def extract_cloze_targets(cloze_text: str) -> tuple[str, ...]:
    """Extract unique target phrases from ``{{c1::answer}}`` cloze markers."""
    cleaned_source = strip_audio_tags(cloze_text)
    matches = (
        _clean_phrase(match.group(1))
        for match in _CLOZE_PATTERN.finditer(cleaned_source)
    )
    return _deduplicate_terms(matches)


def _escape_md_cell(value: str) -> str:
    """Sanitize text for safe rendering inside a single-line Markdown table cell."""
    return _WHITESPACE_RE.sub(" ", value).strip().replace("|", "\\|")


@dataclass(frozen=True, slots=True)
class ExposureMetadata:
    """Optional structured pedagogical metadata supplied by the external LLM."""

    keywords: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    structures: tuple[str, ...] = ()
    vocabulary: tuple[str, ...] = ()
    pedagogical_notes: str | None = None

    def __post_init__(self) -> None:
        """Sanitize and deduplicate metadata lists and optional notes."""
        object.__setattr__(self, "keywords", _deduplicate_terms(self.keywords))
        object.__setattr__(self, "tags", _deduplicate_terms(self.tags))
        object.__setattr__(self, "structures", _deduplicate_terms(self.structures))
        object.__setattr__(self, "vocabulary", _deduplicate_terms(self.vocabulary))
        cleaned_notes = (
            _clean_phrase(self.pedagogical_notes)
            if self.pedagogical_notes is not None
            else None
        )
        object.__setattr__(
            self,
            "pedagogical_notes",
            normalize_optional_text(cleaned_notes),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to a JSON-compatible dictionary."""
        return {
            "keywords": list(self.keywords),
            "tags": list(self.tags),
            "structures": list(self.structures),
            "vocabulary": list(self.vocabulary),
            "pedagogical_notes": self.pedagogical_notes,
        }


@dataclass(frozen=True, slots=True)
class ExposureRecord:
    """Structured individual JSON artifact tracking English exposure per material."""

    session_id: str
    date: str
    created_at: str
    exposure_status: ExposureStatus
    topic: str
    target_level: str
    format: MaterialFormat
    speakers_count: int
    turns_count: int
    noticing_focus: str | None
    keywords: tuple[str, ...]
    tags: tuple[str, ...]
    structures: tuple[str, ...]
    vocabulary: tuple[str, ...]
    pedagogical_notes: str | None
    metadata_source: MetadataSource = "fallback"
    schema_version: int = EXPOSURE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        """Enforce invariants on exposure history records."""
        if self.schema_version < 1:
            raise InvalidStudyMaterialError("schema_version must be >= 1.")
        object.__setattr__(
            self,
            "session_id",
            require_non_empty_text(self.session_id, "session_id"),
        )
        object.__setattr__(
            self,
            "date",
            require_non_empty_text(self.date, "date"),
        )
        object.__setattr__(
            self,
            "created_at",
            require_non_empty_text(self.created_at, "created_at"),
        )
        if self.exposure_status not in VALID_EXPOSURE_STATUSES:
            raise InvalidStudyMaterialError(
                f"Invalid exposure_status: {self.exposure_status!r}."
            )
        if self.format not in VALID_MATERIAL_FORMATS:
            raise InvalidStudyMaterialError(f"Invalid format: {self.format!r}.")
        if self.metadata_source not in VALID_METADATA_SOURCES:
            raise InvalidStudyMaterialError(
                f"Invalid metadata_source: {self.metadata_source!r}."
            )
        if isinstance(self.speakers_count, bool) or self.speakers_count < 1:
            raise InvalidStudyMaterialError("speakers_count must be >= 1.")
        if isinstance(self.turns_count, bool) or self.turns_count < 1:
            raise InvalidStudyMaterialError("turns_count must be >= 1.")

        object.__setattr__(
            self, "topic", require_non_empty_text(_clean_phrase(self.topic), "topic")
        )
        object.__setattr__(
            self,
            "target_level",
            require_non_empty_text(_clean_phrase(self.target_level), "target_level"),
        )
        clean_focus = (
            _clean_phrase(self.noticing_focus)
            if self.noticing_focus is not None
            else None
        )
        object.__setattr__(self, "noticing_focus", normalize_optional_text(clean_focus))
        object.__setattr__(self, "keywords", _deduplicate_terms(self.keywords))
        object.__setattr__(self, "tags", _deduplicate_terms(self.tags))
        object.__setattr__(self, "structures", _deduplicate_terms(self.structures))
        object.__setattr__(self, "vocabulary", _deduplicate_terms(self.vocabulary))
        clean_notes = (
            _clean_phrase(self.pedagogical_notes)
            if self.pedagogical_notes is not None
            else None
        )
        object.__setattr__(
            self,
            "pedagogical_notes",
            normalize_optional_text(clean_notes),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the record to a JSON-compatible dictionary."""
        return {
            "schema_version": self.schema_version,
            "session_id": self.session_id,
            "date": self.date,
            "created_at": self.created_at,
            "exposure_status": self.exposure_status,
            "topic": self.topic,
            "target_level": self.target_level,
            "format": self.format,
            "speakers_count": self.speakers_count,
            "turns_count": self.turns_count,
            "noticing_focus": self.noticing_focus,
            "keywords": list(self.keywords),
            "tags": list(self.tags),
            "structures": list(self.structures),
            "vocabulary": list(self.vocabulary),
            "pedagogical_notes": self.pedagogical_notes,
            "metadata_source": self.metadata_source,
        }


def build_exposure_record(
    material: StudyMaterial,
    *,
    session_id: str | None = None,
    created_at: datetime | None = None,
    exposure_status: ExposureStatus = "generated",
) -> ExposureRecord:
    """Build an :class:`ExposureRecord` from a validated :class:`StudyMaterial`.

    Prefers structured ``material.exposure_metadata`` supplied by the external
    LLM and deterministically fills any missing facets from ``topic``,
    ``target_level``, ``noticing_focus``, and ``{{c1::...}}`` cloze targets.
    """
    timestamp = (
        created_at.astimezone(UTC) if created_at is not None else datetime.now(UTC)
    )
    resolved_session_id = (session_id or str(uuid.uuid4())).strip()
    clean_topic = _clean_phrase(material.topic) or material.topic
    clean_level = _clean_phrase(material.target_level) or material.target_level
    clean_focus = (
        normalize_optional_text(_clean_phrase(material.noticing_focus))
        if material.noticing_focus is not None
        else None
    )

    unique_speakers = {
        turn.speaker.strip().casefold() for turn in material.ordered_turns
    }
    speakers_count = max(len(unique_speakers), 1)
    material_format: MaterialFormat = "monologue" if speakers_count == 1 else "dialogue"
    turns_count = len(material.turns)

    meta = material.exposure_metadata or ExposureMetadata()
    used_llm = False
    used_fallback = False

    if meta.keywords:
        keywords = meta.keywords
        used_llm = True
    else:
        keywords = _deduplicate_terms((clean_topic,))
        used_fallback = True

    if meta.tags:
        tags = meta.tags
        used_llm = True
    else:
        tags = _deduplicate_terms((material_format, clean_level.lower()))
        used_fallback = True

    if meta.structures:
        structures = meta.structures
        used_llm = True
    elif clean_focus is not None:
        structures = (clean_focus,)
        used_fallback = True
    else:
        structures = ()

    if meta.vocabulary:
        vocabulary = meta.vocabulary
        used_llm = True
    else:
        cloze_items: list[str] = []
        for turn in material.ordered_turns:
            cloze_items.extend(extract_cloze_targets(turn.cloze_text))
        vocabulary = _deduplicate_terms(cloze_items)
        if vocabulary:
            used_fallback = True

    if meta.pedagogical_notes is not None:
        pedagogical_notes: str | None = meta.pedagogical_notes
        used_llm = True
    elif clean_focus is not None:
        pedagogical_notes = (
            f"Practiced {clean_focus} in a {clean_level} {material_format} "
            f"about {clean_topic}."
        )
        used_fallback = True
    else:
        pedagogical_notes = None

    if used_llm and used_fallback:
        metadata_source: MetadataSource = "mixed"
    elif used_llm:
        metadata_source = "llm"
    else:
        metadata_source = "fallback"

    return ExposureRecord(
        session_id=resolved_session_id,
        date=timestamp.strftime("%Y-%m-%d"),
        created_at=timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        exposure_status=exposure_status,
        topic=clean_topic,
        target_level=clean_level,
        format=material_format,
        speakers_count=speakers_count,
        turns_count=turns_count,
        noticing_focus=clean_focus,
        keywords=keywords,
        tags=tags,
        structures=structures,
        vocabulary=vocabulary,
        pedagogical_notes=pedagogical_notes,
        metadata_source=metadata_source,
    )


@dataclass(slots=True)
class _AggregatedTerm:
    label: str
    count: int = 0
    exposed: int = 0
    generated: int = 0
    last_seen: str = ""


def _aggregate_terms(
    records: Sequence[ExposureRecord],
    field_name: str,
) -> list[_AggregatedTerm]:
    """Deduplicate and count terms across exposure records by recency/frequency."""
    buckets: dict[str, _AggregatedTerm] = {}
    for record in records:
        values: tuple[str, ...] = getattr(record, field_name)
        seen_in_record: set[str] = set()
        for value in values:
            key = value.casefold()
            if key in seen_in_record:
                continue
            seen_in_record.add(key)
            bucket = buckets.get(key)
            if bucket is None:
                bucket = _AggregatedTerm(label=value, last_seen=record.date)
                buckets[key] = bucket
            elif record.date > bucket.last_seen:
                bucket.last_seen = record.date
            bucket.count += 1
            if record.exposure_status == "exposed":
                bucket.exposed += 1
            else:
                bucket.generated += 1

    return sorted(
        buckets.values(),
        key=lambda item: (
            -item.count,
            _invert_date(item.last_seen),
            item.label.lower(),
        ),
    )


def _invert_date(date_str: str) -> str:
    """Invert ASCII digits in ISO dates so ascending sort yields newest first."""
    return "".join(chr(ord("9") - int(ch)) if ch.isdigit() else ch for ch in date_str)


def _render_term_table(
    heading: str,
    col_header: str,
    items: Sequence[_AggregatedTerm],
    *,
    include_status_breakdown: bool = True,
) -> list[str]:
    lines = [f"## {heading}", ""]
    if not items:
        lines.extend(["_None recorded._", ""])
        return lines

    if include_status_breakdown:
        lines.append(f"| {col_header} | Count | Exposed | Generated | Last Seen |")
        lines.append("| --- | ---: | ---: | ---: | --- |")
        for item in items:
            lines.append(
                f"| {_escape_md_cell(item.label)} | {item.count} | {item.exposed} "
                f"| {item.generated} | {item.last_seen} |"
            )
    else:
        lines.append(f"| {col_header} | Count | Last Seen |")
        lines.append("| --- | ---: | --- |")
        for item in items:
            lines.append(
                f"| {_escape_md_cell(item.label)} | {item.count} | {item.last_seen} |"
            )
    lines.append("")
    return lines


def _synthesize_observations(records: Sequence[ExposureRecord]) -> list[str]:
    """Group and deduplicate pedagogical notes by recurring structure or theme."""
    lines = ["## Synthesized Pedagogical Observations", ""]
    groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
    display_labels: dict[str, str] = {}

    for record in records:
        if not record.pedagogical_notes:
            continue
        if record.structures:
            anchor = record.structures[0]
        elif record.noticing_focus:
            anchor = record.noticing_focus
        elif record.tags:
            anchor = record.tags[0]
        elif record.keywords:
            anchor = record.keywords[0]
        else:
            anchor = "General"

        anchor_key = anchor.casefold()
        display_labels.setdefault(anchor_key, anchor)
        groups[anchor_key].append((record.date, record.pedagogical_notes))

    if not groups:
        lines.extend(["_No pedagogical notes recorded._", ""])
        return lines

    sorted_groups = sorted(
        groups.items(),
        key=lambda entry: (
            -len(entry[1]),
            _invert_date(max(date for date, _ in entry[1])),
            display_labels[entry[0]].lower(),
        ),
    )

    for anchor_key, entries in sorted_groups:
        label = display_labels[anchor_key]
        dates = sorted(date for date, _ in entries)
        date_range = dates[0] if dates[0] == dates[-1] else f"{dates[0]} to {dates[-1]}"
        unique_notes: list[str] = []
        seen_notes: set[str] = set()
        for _, note in sorted(entries, key=lambda pair: pair[0], reverse=True):
            note_key = note.casefold()
            if note_key not in seen_notes:
                seen_notes.add(note_key)
                unique_notes.append(note)

        session_word = "session" if len(entries) == 1 else "sessions"
        summary = " / ".join(unique_notes[:3])
        if len(unique_notes) > 3:
            summary += f" (+{len(unique_notes) - 3} more unique notes)"
        lines.append(
            f"- **{label}** ({len(entries)} {session_word}, {date_range}): {summary}"
        )

    lines.append("")
    return lines


def compile_exposure_history_markdown(records: Sequence[ExposureRecord]) -> str:
    """Compile structured exposure records into a concise, deduplicated Markdown.

    Explicitly frames the document as an **exposure** record (generated and/or
    presented materials) rather than mastery evidence, grouping recurring
    keywords, tags, structures, vocabulary, and pedagogical observations.
    """
    lines = [
        "# English Exposure History",
        "",
        "> **Exposure Notice:** This file records English study **exposure** "
        "(materials generated and/or presented to the learner). Appearance in this "
        "file does **not** imply that a structure, keyword, or vocabulary item has "
        "been mastered or retained.",
        "",
    ]

    if not records:
        lines.extend(
            [
                "No exposure records have been saved yet.",
                "",
            ]
        )
        return "\n".join(lines)

    ordered = sorted(
        records,
        key=lambda rec: (rec.date, rec.created_at, rec.session_id),
        reverse=True,
    )
    dates = sorted(rec.date for rec in ordered)
    date_span = dates[0] if dates[0] == dates[-1] else f"{dates[0]} to {dates[-1]}"
    exposed_count = sum(1 for rec in ordered if rec.exposure_status == "exposed")
    generated_count = sum(1 for rec in ordered if rec.exposure_status == "generated")

    level_counts: dict[str, int] = defaultdict(int)
    format_counts: dict[str, int] = defaultdict(int)
    for rec in ordered:
        level_counts[rec.target_level] += 1
        format_counts[rec.format] += 1

    levels_summary = ", ".join(
        f"{level}: {count}" for level, count in sorted(level_counts.items())
    )
    formats_summary = ", ".join(
        f"{fmt}: {count}" for fmt, count in sorted(format_counts.items())
    )

    lines.extend(
        [
            "## Summary",
            "",
            f"- **Total materials:** {len(ordered)} "
            f"(`exposed`: {exposed_count}, `generated`: {generated_count})",
            f"- **Date range:** {date_span}",
            f"- **Levels:** {levels_summary}",
            f"- **Formats:** {formats_summary}",
            "",
        ]
    )

    lines.extend(
        _render_term_table(
            "Thematic Keywords",
            "Keyword",
            _aggregate_terms(ordered, "keywords"),
        )
    )
    lines.extend(
        _render_term_table(
            "Tags",
            "Tag",
            _aggregate_terms(ordered, "tags"),
            include_status_breakdown=False,
        )
    )
    lines.extend(
        _render_term_table(
            "Grammatical & Linguistic Structures",
            "Structure",
            _aggregate_terms(ordered, "structures"),
        )
    )
    lines.extend(
        _render_term_table(
            "Vocabulary & Expressions",
            "Item",
            _aggregate_terms(ordered, "vocabulary"),
        )
    )
    lines.extend(_synthesize_observations(ordered))

    lines.extend(
        [
            "## Session Index",
            "",
            "| Date | Status | Level | Format | Topic |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for rec in ordered:
        lines.append(
            f"| {rec.date} | `{rec.exposure_status}` | {rec.target_level} "
            f"| {rec.format} | {_escape_md_cell(rec.topic)} |"
        )
    lines.append("")

    return "\n".join(lines)
