from datetime import UTC, datetime

import pytest

from domain import (
    DialogueTurn,
    ExposureMetadata,
    ExposureRecord,
    InvalidStudyMaterialError,
    StudyMaterial,
    build_exposure_record,
    compile_exposure_history_markdown,
    extract_cloze_targets,
)

pytestmark = pytest.mark.unit


def _sample_turns() -> tuple[DialogueTurn, ...]:
    return (
        DialogueTurn(
            order=1,
            speaker="Maya",
            text="Could we push the demo back to Friday?",
            slash_reading="Could we push / the demo back to Friday?",
            cloze_text=("Could we {{c1::push the demo back::phrasal verb}} to Friday?"),
            tone_emotion="hesitant",
            pace="natural",
            voice_profile="voice_slot_B",
        ),
        DialogueTurn(
            order=2,
            speaker="David",
            text="Works for me, as long as we lock the scope.",
            slash_reading="Works for me, / as long as we lock the scope.",
            cloze_text=("Works for me, {{c1::as long as}} we {{c1::lock the scope}}."),
            tone_emotion="calm",
            pace="natural",
            voice_profile="voice_slot_C",
        ),
    )


def test_extract_cloze_targets_strips_tags_hints_and_duplicates() -> None:
    targets = extract_cloze_targets(
        "We should {{c1::[rushed] push back::phrasal verb}} and "
        "{{c1::Push Back}} before {{c1::Friday}}."
    )
    assert targets == ("push back", "Friday")


def test_build_exposure_record_prefers_llm_metadata_and_strips_tags() -> None:
    material = StudyMaterial(
        topic="[excited] Negotiating deadlines in a sprint review",
        target_level="B2",
        noticing_focus="[calm] Hedging expressions",
        turns=_sample_turns(),
        exposure_metadata=ExposureMetadata(
            keywords=("deadline negotiation", "Deadline Negotiation", "[sighs] scrum"),
            tags=("workplace", "dialogue", "WORKPLACE"),
            structures=("could we + base verb", "as long as + present simple"),
            vocabulary=("push the demo back", "lock the scope"),
            pedagogical_notes="[warmly] Focused on softeners under mild pressure.",
        ),
    )

    record = build_exposure_record(
        material,
        session_id="sess-001",
        created_at=datetime(2026, 12, 24, 15, 30, 0, tzinfo=UTC),
    )

    assert record.schema_version == 1
    assert record.session_id == "sess-001"
    assert record.date == "2026-12-24"
    assert record.created_at == "2026-12-24T15:30:00Z"
    assert record.exposure_status == "generated"
    assert record.metadata_source == "llm"
    assert record.topic == "Negotiating deadlines in a sprint review"
    assert record.noticing_focus == "Hedging expressions"
    assert record.format == "dialogue"
    assert record.speakers_count == 2
    assert record.turns_count == 2
    assert record.keywords == ("deadline negotiation", "scrum")
    assert record.tags == ("workplace", "dialogue")
    assert record.structures == ("could we + base verb", "as long as + present simple")
    assert record.vocabulary == ("push the demo back", "lock the scope")
    assert record.pedagogical_notes == "Focused on softeners under mild pressure."


def test_build_exposure_record_falls_back_for_legacy_material() -> None:
    material = StudyMaterial(
        topic="Daily habits",
        target_level="B1",
        noticing_focus="Present simple routines",
        turns=(
            DialogueTurn(
                order=1,
                speaker="Elena",
                text="Small steps add up quickly.",
                slash_reading="Small steps / add up quickly.",
                cloze_text="Small steps {{c1::add up}} quickly.",
                voice_profile="voice_slot_D",
            ),
        ),
    )

    record = build_exposure_record(
        material,
        session_id="legacy-001",
        created_at=datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC),
    )

    assert record.metadata_source == "fallback"
    assert record.format == "monologue"
    assert record.speakers_count == 1
    assert record.keywords == ("Daily habits",)
    assert record.tags == ("monologue", "b1")
    assert record.structures == ("Present simple routines",)
    assert record.vocabulary == ("add up",)
    assert record.pedagogical_notes is not None
    assert "Present simple routines" in record.pedagogical_notes


def test_build_exposure_record_marks_mixed_source_when_partial() -> None:
    material = StudyMaterial(
        topic="Daily habits",
        target_level="B1",
        noticing_focus="Present simple",
        turns=_sample_turns(),
        exposure_metadata=ExposureMetadata(keywords=("habits",)),
    )

    record = build_exposure_record(material, session_id="mixed-001")
    assert record.metadata_source == "mixed"
    assert record.keywords == ("habits",)
    assert record.vocabulary == ("push the demo back", "as long as", "lock the scope")


def test_exposure_record_validates_invariants() -> None:
    with pytest.raises(InvalidStudyMaterialError, match="exposure_status"):
        ExposureRecord(
            session_id="s1",
            date="2026-12-24",
            created_at="2026-12-24T00:00:00Z",
            exposure_status="mastered",  # type: ignore[arg-type]
            topic="Topic",
            target_level="B2",
            format="dialogue",
            speakers_count=2,
            turns_count=2,
            noticing_focus=None,
            keywords=(),
            tags=(),
            structures=(),
            vocabulary=(),
            pedagogical_notes=None,
        )


def test_compile_exposure_history_markdown_deduplicates_and_synthesizes() -> None:
    rec1 = ExposureRecord(
        session_id="s1",
        date="2026-12-10",
        created_at="2026-12-10T10:00:00Z",
        exposure_status="exposed",
        topic="Sprint planning | retro",
        target_level="B2",
        format="dialogue",
        speakers_count=2,
        turns_count=6,
        noticing_focus="Hedging",
        keywords=("deadline negotiation", "workplace"),
        tags=("workplace", "hedging"),
        structures=("could we + base verb", "as long as + present simple"),
        vocabulary=("push back", "lock the scope"),
        pedagogical_notes="Polite softening worked well in team planning.",
        metadata_source="llm",
    )
    rec2 = ExposureRecord(
        session_id="s2",
        date="2026-12-24",
        created_at="2026-12-24T12:00:00Z",
        exposure_status="generated",
        topic="Escalating a release delay",
        target_level="B2",
        format="dialogue",
        speakers_count=2,
        turns_count=8,
        noticing_focus="Hedging",
        keywords=("Deadline Negotiation", "incident"),
        tags=("workplace", "release"),
        structures=("Could we + base verb", "even though + clause"),
        vocabulary=("Push Back", "buy time"),
        pedagogical_notes="Polite softening worked well in team planning.",
        metadata_source="llm",
    )

    markdown = compile_exposure_history_markdown([rec1, rec2])

    assert "# English Exposure History" in markdown
    assert "does **not** imply" in markdown
    assert "mastered" in markdown
    assert "`exposed`: 1, `generated`: 1" in markdown
    assert "2026-12-10 to 2026-12-24" in markdown
    assert "| Deadline Negotiation | 2 | 1 | 1 | 2026-12-24 |" in markdown
    assert "| Could we + base verb | 2 | 1 | 1 | 2026-12-24 |" in markdown
    assert "| Push Back | 2 | 1 | 1 | 2026-12-24 |" in markdown
    assert "| Sprint planning \\| retro |" in markdown
    # Identical pedagogical notes are deduplicated into one synthesized entry
    assert markdown.count("Polite softening worked well in team planning.") == 1
    assert "(2 sessions, 2026-12-10 to 2026-12-24)" in markdown
    # Raw JSON payloads / full transcripts must not be dumped
    assert '"session_id"' not in markdown


def test_compile_exposure_history_markdown_handles_empty_collection() -> None:
    markdown = compile_exposure_history_markdown([])
    assert "No exposure records have been saved yet." in markdown
    assert "does **not** imply" in markdown
