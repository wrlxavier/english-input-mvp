#!/usr/bin/env python3
"""Thin CLI wrapper around :class:`ElevenLabsAudioSynthesizer`.

Reads a study-material JSON file matching ``docs/CONTRACT.md`` and writes the
synthesized ``audio.mp3`` using defaults from ``.env`` / ``Settings``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parents[1] / "app" / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from domain import DialogueTurn, StudyMaterial  # noqa: E402
from infrastructure.audio import (  # noqa: E402
    ElevenLabsAudioSynthesizer,
    HttpPostClient,
    normalize_slot_key,
    redact_secret,
)
from infrastructure.config.settings import Settings  # noqa: E402


def parse_voice_map_entries(entries: Sequence[str]) -> dict[str, str]:
    """Parse repeated ``slot=voice_id`` CLI arguments into a normalized map."""
    mapping: dict[str, str] = {}
    for entry in entries:
        if "=" not in entry:
            raise ValueError(
                f"Invalid --voice-map entry '{entry}'. Expected format: slot=voice_id."
            )
        slot, voice_id = entry.split("=", maxsplit=1)
        slot_key = normalize_slot_key(slot)
        cleaned_voice_id = voice_id.strip()
        if not slot_key or not cleaned_voice_id:
            raise ValueError(
                f"Invalid --voice-map entry '{entry}'. "
                "Both slot and voice_id must be non-empty."
            )
        mapping[slot_key] = cleaned_voice_id
    return mapping


def load_material_from_json(material_json_path: Path) -> StudyMaterial:
    """Load and validate a :class:`StudyMaterial` from a JSON file."""
    raw: Any = json.loads(material_json_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Material JSON must be a top-level object.")

    raw_turns = raw.get("turns")
    if not isinstance(raw_turns, list) or not raw_turns:
        raise ValueError("Material JSON must contain a non-empty 'turns' array.")

    turns = tuple(
        DialogueTurn(
            order=int(item["order"]),
            speaker=str(item["speaker"]),
            text=str(item["text"]),
            slash_reading=str(item["slash_reading"]),
            cloze_text=str(item["cloze_text"]),
            tone_emotion=item.get("tone_emotion"),
            pace=item.get("pace"),
            voice_profile=item.get("voice_profile"),
            tts_text=item.get("tts_text"),
        )
        for item in raw_turns
    )
    return StudyMaterial(
        topic=str(raw["topic"]),
        target_level=str(raw["target_level"]),
        noticing_focus=raw.get("noticing_focus"),
        turns=turns,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Synthesize study material audio via ElevenLabs into a single MP3 file "
            "using defaults from .env."
        )
    )
    parser.add_argument(
        "material_json",
        type=Path,
        help="Path to the study material JSON file.",
    )
    parser.add_argument(
        "output_path",
        type=Path,
        nargs="?",
        default=None,
        help="Output MP3 path (defaults to audio.mp3 next to material_json).",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Optional .env file to load defaults from (default: .env).",
    )
    parser.add_argument(
        "--voice-map",
        action="append",
        default=[],
        metavar="SLOT=VOICE_ID",
        help="Override or add a voice_profile slot mapping (repeatable).",
    )
    parser.add_argument(
        "--default-voice",
        default=None,
        help="Fallback ElevenLabs voice ID when a turn slot is missing or unmapped.",
    )
    parser.add_argument(
        "--model-id",
        default=None,
        help="Override ELEVENLABS_MODEL_ID.",
    )
    parser.add_argument(
        "--output-format",
        default=None,
        help="Override ELEVENLABS_OUTPUT_FORMAT.",
    )
    parser.add_argument(
        "--pause-sec",
        type=float,
        default=None,
        help="Override ELEVENLABS_PAUSE_SEC.",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    http_client: HttpPostClient | None = None,
    concat_fn: Callable[[Sequence[Path], Path, float], None] | None = None,
) -> int:
    """CLI entry point for generating study material audio."""
    args = _build_parser().parse_args(argv)
    settings = Settings(_env_file=args.env_file)  # type: ignore[call-arg]
    extra_voice_map = parse_voice_map_entries(args.voice_map)
    material = load_material_from_json(args.material_json)

    synthesizer = ElevenLabsAudioSynthesizer.from_settings(
        settings,
        extra_voice_map=extra_voice_map,
        default_voice_id=args.default_voice,
        model_id=args.model_id,
        output_format=args.output_format,
        pause_sec=args.pause_sec,
        http_client=http_client,
        concat_fn=concat_fn,
    )
    api_key = (
        settings.elevenlabs_api_key.get_secret_value()
        if settings.elevenlabs_api_key is not None
        else ""
    )

    try:
        audio_bytes = synthesizer.synthesize(material).merged_mp3
    except Exception as error:
        redacted = redact_secret(str(error), api_key)
        if redacted != str(error):
            raise RuntimeError(redacted) from None
        raise

    output_path = (
        args.output_path
        if args.output_path is not None
        else args.material_json.parent / "audio.mp3"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(audio_bytes)
    print(f"Generated {output_path} ({len(audio_bytes)} bytes)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
