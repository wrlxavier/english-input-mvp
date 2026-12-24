from collections.abc import Mapping

import pytest

from application import (
    AUDIO_FILENAME,
    BUNDLE_ENTRIES,
    CLOZE_PDF_FILENAME,
    FULL_TEXT_PDF_FILENAME,
    GenerateStudyBundleUseCase,
    RenderedStudyPdfs,
    build_bundle_filename,
)
from domain import DialogueTurn, StudyMaterial

pytestmark = pytest.mark.unit


class FakeAudioSynthesizer:
    def __init__(self, payload: bytes = b"fake-mp3-bytes") -> None:
        self.payload = payload
        self.seen_materials: list[StudyMaterial] = []

    def synthesize(self, material: StudyMaterial) -> bytes:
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
                speaker="Liam",
                text="That works for me.",
                slash_reading="That works / for me.",
                cloze_text="{{c1::That works}} for me.",
                tone_emotion="calm",
                pace="natural",
                voice_profile="voice_slot_B",
            ),
            DialogueTurn(
                order=1,
                speaker="Maya",
                text="Could we push it back?",
                slash_reading="Could we / push it back?",
                cloze_text="Could we {{c1::push it back}}?",
                tone_emotion="hesitant",
                pace="natural",
                voice_profile="voice_slot_A",
            ),
        ),
    )


def test_generate_study_bundle_orders_turns_and_packages_exact_three_files() -> None:
    audio = FakeAudioSynthesizer(b"audio-payload")
    pdf = FakePdfRenderer(b"cloze-pdf", b"full-pdf")
    packager = FakeBundlePackager(b"zip-payload")
    use_case = GenerateStudyBundleUseCase(
        audio_synthesizer=audio,
        pdf_renderer=pdf,
        bundle_packager=packager,
    )

    bundle = use_case.execute(_sample_material())

    assert bundle.filename == "negotiating-deadlines-in-a-sprint-review.zip"
    assert bundle.content == b"zip-payload"
    assert bundle.entries == BUNDLE_ENTRIES
    assert [turn.order for turn in audio.seen_materials[0].turns] == [1, 2]
    assert [turn.order for turn in pdf.seen_materials[0].turns] == [1, 2]
    assert packager.received_files == [
        {
            AUDIO_FILENAME: b"audio-payload",
            CLOZE_PDF_FILENAME: b"cloze-pdf",
            FULL_TEXT_PDF_FILENAME: b"full-pdf",
        }
    ]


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
