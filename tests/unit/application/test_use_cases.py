import json
from collections.abc import Mapping

import pytest

from application import (
    AUDIO_FILENAME,
    AUDIO_PARTS_DIR,
    CLOZE_PDF_FILENAME,
    EXPOSURE_JSON_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    MATERIAL_JSON_FILENAME,
    PROMPT_OPTIONS_FILENAME,
    PROMPT_TEXT_FILENAME,
    BundleArtifactsInput,
    GenerateStudyBundleUseCase,
    RenderedStudyPdfs,
    SynthesizedAudio,
    build_bundle_filename,
)
from domain import DialogueTurn, StudyMaterial

pytestmark = pytest.mark.unit


class FakeAudioSynthesizer:
    def __init__(self, payload: SynthesizedAudio | None = None) -> None:
        self.payload = payload or SynthesizedAudio(
            merged_mp3=b"fake-mp3-bytes",
            turn_clips=(
                ("turn_01.mp3", b"clip-1"),
                ("turn_02.mp3", b"clip-2"),
            ),
        )
        self.seen_materials: list[StudyMaterial] = []

    def synthesize(self, material: StudyMaterial) -> SynthesizedAudio:
        self.seen_materials.append(material)
        return self.payload


class FakePdfRenderer:
    def __init__(
        self,
        cloze_pdf: bytes = b"%PDF-cloze",
        full_text_pdf: bytes = b"%PDF-full",
    ) -> None:
        self.pdfs = RenderedStudyPdfs(
            cloze_pdf=cloze_pdf,
            full_text_pdf=full_text_pdf,
        )
        self.seen_materials: list[StudyMaterial] = []

    def render(self, material: StudyMaterial) -> RenderedStudyPdfs:
        self.seen_materials.append(material)
        return self.pdfs


class FakeBundlePackager:
    def __init__(self, archive: bytes = b"PK-fake-zip") -> None:
        self.archive = archive
        self.received_files: list[dict[str, bytes]] = []

    def package(self, files: Mapping[str, bytes]) -> bytes:
        self.received_files.append(dict(files))
        return self.archive


def _sample_material() -> StudyMaterial:
    return StudyMaterial(
        topic="Negotiating deadlines in a sprint review!",
        target_level="B2",
        noticing_focus="Hedging expressions",
        turns=(
            DialogueTurn(
                order=2,
                speaker="David",
                text="That works for me.",
                slash_reading="That works / for me.",
                cloze_text="{{c1::That works}} for me.",
                tone_emotion="calm",
                pace="natural",
                voice_profile="voice_slot_C",
            ),
            DialogueTurn(
                order=1,
                speaker="Maya",
                text="Could we push it back?",
                slash_reading="Could we / push it back?",
                cloze_text="Could we {{c1::push it back}}?",
                tone_emotion="hesitant",
                pace="natural",
                voice_profile="voice_slot_B",
            ),
        ),
    )


def test_generate_study_bundle_orders_turns_and_preserves_artifacts() -> None:
    audio = FakeAudioSynthesizer(
        SynthesizedAudio(
            merged_mp3=b"audio-payload",
            turn_clips=(("turn_01.mp3", b"c1"), ("turn_02.mp3", b"c2")),
        )
    )
    pdf = FakePdfRenderer(b"cloze-pdf", b"full-pdf")
    packager = FakeBundlePackager(b"zip-payload")
    use_case = GenerateStudyBundleUseCase(
        audio_synthesizer=audio,
        pdf_renderer=pdf,
        bundle_packager=packager,
    )
    prompt_options = {"topic": "Sprint review", "speakers_count": 2, "turns_count": 2}
    raw_material_json = {
        "topic": "Negotiating deadlines in a sprint review!",
        "extra": 1,
    }

    bundle = use_case.execute(
        _sample_material(),
        artifacts=BundleArtifactsInput(
            prompt_options=prompt_options,
            generated_prompt="  Final prompt text  ",
            material_json=raw_material_json,
        ),
    )

    assert bundle.filename == "negotiating-deadlines-in-a-sprint-review.zip"
    assert bundle.content == b"zip-payload"
    assert bundle.entries == (
        AUDIO_FILENAME,
        CLOZE_PDF_FILENAME,
        FULL_TEXT_PDF_FILENAME,
        PROMPT_OPTIONS_FILENAME,
        PROMPT_TEXT_FILENAME,
        MATERIAL_JSON_FILENAME,
        EXPOSURE_JSON_FILENAME,
        f"{AUDIO_PARTS_DIR}/turn_01.mp3",
        f"{AUDIO_PARTS_DIR}/turn_02.mp3",
    )
    assert [turn.order for turn in audio.seen_materials[0].turns] == [1, 2]
    assert [turn.order for turn in pdf.seen_materials[0].turns] == [1, 2]

    packaged = packager.received_files[0]
    assert packaged[AUDIO_FILENAME] == b"audio-payload"
    assert packaged[CLOZE_PDF_FILENAME] == b"cloze-pdf"
    assert packaged[FULL_TEXT_PDF_FILENAME] == b"full-pdf"
    assert json.loads(packaged[PROMPT_OPTIONS_FILENAME]) == prompt_options
    assert packaged[PROMPT_TEXT_FILENAME] == b"Final prompt text\n"
    assert json.loads(packaged[MATERIAL_JSON_FILENAME]) == raw_material_json
    assert packaged[f"{AUDIO_PARTS_DIR}/turn_01.mp3"] == b"c1"
    assert packaged[f"{AUDIO_PARTS_DIR}/turn_02.mp3"] == b"c2"


def test_generate_study_bundle_serializes_material_when_artifacts_omitted() -> None:
    audio = FakeAudioSynthesizer(
        SynthesizedAudio(
            merged_mp3=b"merged",
            turn_clips=(("turn_01.mp3", b"c1"),),
        )
    )
    packager = FakeBundlePackager()
    use_case = GenerateStudyBundleUseCase(
        audio_synthesizer=audio,
        pdf_renderer=FakePdfRenderer(),
        bundle_packager=packager,
    )

    bundle = use_case.execute(_sample_material())

    assert PROMPT_OPTIONS_FILENAME not in bundle.entries
    assert PROMPT_TEXT_FILENAME not in bundle.entries
    assert MATERIAL_JSON_FILENAME in bundle.entries
    saved_material = json.loads(packager.received_files[0][MATERIAL_JSON_FILENAME])
    assert [turn["order"] for turn in saved_material["turns"]] == [1, 2]
    assert "tts_text" in saved_material["turns"][0]

    assert EXPOSURE_JSON_FILENAME in bundle.entries
    saved_exposure = json.loads(packager.received_files[0][EXPOSURE_JSON_FILENAME])
    assert saved_exposure["exposure_status"] == "generated"
    assert saved_exposure["metadata_source"] == "fallback"
    assert saved_exposure["vocabulary"] == ["push it back", "That works"]


@pytest.mark.parametrize(
    ("topic", "expected"),
    [
        ("Negotiating deadlines", "negotiating-deadlines.zip"),
        ("Café & Résumé: B2 Practice!", "cafe-resume-b2-practice.zip"),
        ("!!!", "study-material.zip"),
        ("a" * 120, f"{'a' * 80}.zip"),
    ],
)
def test_build_bundle_filename_slugifies_safely(topic: str, expected: str) -> None:
    assert build_bundle_filename(topic) == expected
