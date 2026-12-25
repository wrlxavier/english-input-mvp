"""Use case for orchestrating stateless study bundle generation."""

import json
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from application.ports import AudioSynthesizer, BundlePackager, PdfRenderer
from domain import StudyMaterial, build_exposure_record

AUDIO_FILENAME = "audio.mp3"
CLOZE_PDF_FILENAME = "01_dictation_cloze.pdf"
FULL_TEXT_PDF_FILENAME = "02_full_text_slash_reading.pdf"

ARTIFACTS_DIR = "artifacts"
AUDIO_PARTS_DIR = f"{ARTIFACTS_DIR}/audio_parts"
PROMPT_OPTIONS_FILENAME = f"{ARTIFACTS_DIR}/prompt_options.json"
PROMPT_TEXT_FILENAME = f"{ARTIFACTS_DIR}/prompt.txt"
MATERIAL_JSON_FILENAME = f"{ARTIFACTS_DIR}/material.json"
EXPOSURE_JSON_FILENAME = f"{ARTIFACTS_DIR}/exposure.json"

CORE_BUNDLE_ENTRIES: tuple[str, str, str] = (
    AUDIO_FILENAME,
    CLOZE_PDF_FILENAME,
    FULL_TEXT_PDF_FILENAME,
)

_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")


def build_bundle_filename(topic: str) -> str:
    """Build a safe lowercase ``.zip`` download filename from a topic string."""
    normalized = (
        unicodedata.normalize("NFKD", topic).encode("ascii", "ignore").decode("ascii")
    )
    slug = _NON_SLUG_RE.sub("-", normalized.lower()).strip("-")
    if not slug:
        slug = "study-material"
    slug = slug[:80].rstrip("-") or "study-material"
    return f"{slug}.zip"


def _serialize_json_bytes(payload: Mapping[str, Any]) -> bytes:
    """Serialize a mapping as pretty-printed UTF-8 JSON with a trailing newline."""
    encoded = json.dumps(payload, ensure_ascii=False, indent=2)
    return f"{encoded}\n".encode()


def _serialize_material_json(material: StudyMaterial) -> bytes:
    """Serialize a :class:`StudyMaterial` aggregate to canonical UTF-8 JSON."""
    payload: dict[str, Any] = {
        "topic": material.topic,
        "target_level": material.target_level,
        "noticing_focus": material.noticing_focus,
        "turns": [
            {
                "order": turn.order,
                "speaker": turn.speaker,
                "tone_emotion": turn.tone_emotion,
                "pace": turn.pace,
                "text": turn.text,
                "tts_text": turn.tts_text,
                "slash_reading": turn.slash_reading,
                "cloze_text": turn.cloze_text,
                "voice_profile": turn.voice_profile,
            }
            for turn in material.ordered_turns
        ],
    }
    if material.exposure_metadata is not None:
        payload["exposure_metadata"] = material.exposure_metadata.to_dict()
    return _serialize_json_bytes(payload)


@dataclass(frozen=True, slots=True)
class BundleArtifactsInput:
    """Optional intermediate workflow inputs preserved inside ``artifacts/``."""

    prompt_options: Mapping[str, Any] | None = None
    generated_prompt: str | None = None
    material_json: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class StudyBundle:
    """Generated in-memory ZIP archive ready for HTTP streaming."""

    filename: str
    content: bytes
    entries: tuple[str, ...]


class GenerateStudyBundleUseCase:
    """Orchestrate audio synthesis, PDF rendering, and ZIP packaging."""

    def __init__(
        self,
        *,
        audio_synthesizer: AudioSynthesizer,
        pdf_renderer: PdfRenderer,
        bundle_packager: BundlePackager,
    ) -> None:
        """Initialize the use case with required infrastructure ports."""
        self._audio_synthesizer = audio_synthesizer
        self._pdf_renderer = pdf_renderer
        self._bundle_packager = bundle_packager

    def execute(
        self,
        material: StudyMaterial,
        *,
        artifacts: BundleArtifactsInput | None = None,
    ) -> StudyBundle:
        """Generate a ZIP bundle with study outputs and intermediate assets."""
        ordered_material = replace(material, turns=material.ordered_turns)
        synthesized_audio = self._audio_synthesizer.synthesize(ordered_material)
        pdfs = self._pdf_renderer.render(ordered_material)

        files: dict[str, bytes] = {
            AUDIO_FILENAME: synthesized_audio.merged_mp3,
            CLOZE_PDF_FILENAME: pdfs.cloze_pdf,
            FULL_TEXT_PDF_FILENAME: pdfs.full_text_pdf,
        }

        if artifacts is not None and artifacts.prompt_options is not None:
            files[PROMPT_OPTIONS_FILENAME] = _serialize_json_bytes(
                artifacts.prompt_options
            )

        if (
            artifacts is not None
            and artifacts.generated_prompt is not None
            and artifacts.generated_prompt.strip()
        ):
            prompt_text = artifacts.generated_prompt.strip() + "\n"
            files[PROMPT_TEXT_FILENAME] = prompt_text.encode("utf-8")

        if artifacts is not None and artifacts.material_json is not None:
            files[MATERIAL_JSON_FILENAME] = _serialize_json_bytes(
                artifacts.material_json
            )
        else:
            files[MATERIAL_JSON_FILENAME] = _serialize_material_json(ordered_material)

        exposure_record = build_exposure_record(ordered_material)
        files[EXPOSURE_JSON_FILENAME] = _serialize_json_bytes(exposure_record.to_dict())

        for clip_name, clip_bytes in synthesized_audio.turn_clips:
            files[f"{AUDIO_PARTS_DIR}/{clip_name}"] = clip_bytes

        zip_bytes = self._bundle_packager.package(files)
        return StudyBundle(
            filename=build_bundle_filename(ordered_material.topic),
            content=zip_bytes,
            entries=tuple(files.keys()),
        )
