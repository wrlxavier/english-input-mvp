#!/usr/bin/env python3
"""Standalone CLI to synthesize multi-speaker session audio via ElevenLabs.

This script is intentionally decoupled from the FastAPI runtime: it uses only
the Python standard library (plus local ``ffmpeg``/``ffprobe`` for joining turn
MP3 files and measuring durations).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Protocol

DEFAULT_MODEL_ID: Final[str] = "eleven_multilingual_v2"
DEFAULT_OUTPUT_FORMAT: Final[str] = "mp3_44100_128"
DEFAULT_PAUSE_SEC: Final[float] = 0.45
DEFAULT_OUTPUT_FILENAME: Final[str] = "audio.mp3"
DEFAULT_WRITE_TIMESTAMPS: Final[bool] = False
CACHE_MANIFEST_FILENAME: Final[str] = "cache_manifest.json"
ELEVENLABS_BASE_URL: Final[str] = "https://api.elevenlabs.io/v1/text-to-speech"
_TRUTHY_VALUES: Final[frozenset[str]] = frozenset({"1", "true", "yes", "on"})
_FALSY_VALUES: Final[frozenset[str]] = frozenset({"0", "false", "no", "off"})
_VOICE_SETTING_ENV_MAP: Final[tuple[tuple[str, str], ...]] = (
    ("ELEVENLABS_STABILITY", "stability"),
    ("ELEVENLABS_SIMILARITY_BOOST", "similarity_boost"),
    ("ELEVENLABS_STYLE", "style"),
    ("ELEVENLABS_SPEED", "speed"),
)


def _redact_secret(text: str, secret: str) -> str:
    """Replace any occurrence of a non-empty secret value in text."""
    if not secret:
        return text
    return text.replace(secret, "[REDACTED]")


class HttpPostClient(Protocol):
    """Minimal HTTP POST protocol so unit tests can inject a mock client."""

    def post_json(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
    ) -> bytes:
        """Send a JSON POST request and return raw response bytes."""


class UrllibPostClient:
    """Default stdlib HTTP POST client for calling ElevenLabs TTS."""

    def __init__(self, timeout_sec: float = 60.0) -> None:
        """Configure request timeout in seconds."""
        self._timeout_sec = timeout_sec

    def post_json(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
    ) -> bytes:
        """POST JSON payload and return raw audio bytes."""
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers=dict(headers),
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_sec) as response:
                data: bytes = response.read()
                return data
        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="replace").strip()
            detail = f": {error_body}" if error_body else ""
            raise RuntimeError(
                f"ElevenLabs API returned HTTP {error.code}{detail}"
            ) from error
        except urllib.error.URLError as error:
            raise RuntimeError(
                f"Failed to reach ElevenLabs API: {error.reason}"
            ) from error


@dataclass(frozen=True, slots=True)
class SynthesisConfig:
    """Resolved ElevenLabs synthesis configuration from env defaults and CLI flags."""

    api_key: str
    voice_map: dict[str, str]
    default_voice_id: str | None
    model_id: str
    output_format: str
    pause_sec: float
    output_filename: str
    write_timestamps: bool
    voice_settings: dict[str, float]


@dataclass(frozen=True, slots=True)
class TurnTiming:
    """Calculated timestamp range for a single synthesized dialogue turn."""

    order: int
    start_sec: float
    end_sec: float


@dataclass(frozen=True, slots=True)
class GenerationSummary:
    """Result summary returned by :func:`generate_session_audio`."""

    output_path: Path
    synthesized_turns: tuple[str, ...]
    cached_turns: tuple[str, ...]
    timings: tuple[TurnTiming, ...]


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _atomic_write_json(target: Path, payload: Mapping[str, Any]) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, indent=2)
    _atomic_write_bytes(target, f"{encoded}\n".encode())


def load_env_file(env_path: Path) -> dict[str, str]:
    """Parse key-value pairs from a simple ``.env`` file if it exists."""
    if not env_path.is_file():
        return {}

    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        cleaned_key = key.strip()
        cleaned_value = value.strip()
        if (
            len(cleaned_value) >= 2
            and cleaned_value[0] == cleaned_value[-1]
            and cleaned_value[0] in {'"', "'"}
        ):
            cleaned_value = cleaned_value[1:-1]
        if cleaned_key:
            values[cleaned_key] = cleaned_value
    return values


def _normalize_slot_key(raw: str) -> str:
    return raw.strip().lower().replace("-", "_").replace(" ", "_")


def parse_voice_map_entries(entries: Sequence[str]) -> dict[str, str]:
    """Parse repeated ``slot=voice_id`` CLI arguments into a mapping."""
    mapping: dict[str, str] = {}
    for entry in entries:
        if "=" not in entry:
            raise ValueError(
                f"Invalid --voice-map entry '{entry}'. Expected format: slot=voice_id."
            )
        slot, voice_id = entry.split("=", maxsplit=1)
        slot_key = _normalize_slot_key(slot)
        cleaned_voice_id = voice_id.strip()
        if not slot_key or not cleaned_voice_id:
            raise ValueError(
                f"Invalid --voice-map entry '{entry}'. "
                "Both slot and voice_id must be non-empty."
            )
        mapping[slot_key] = cleaned_voice_id
    return mapping


def build_voice_map(
    env: Mapping[str, str],
    cli_voice_map: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Build normalized voice-slot mapping from env vars and CLI overrides."""
    resolved: dict[str, str] = {}
    prefix = "ELEVENLABS_VOICE_"
    for key, value in env.items():
        if not key.startswith(prefix):
            continue
        cleaned_value = value.strip()
        if not cleaned_value:
            continue
        suffix = _normalize_slot_key(key[len(prefix) :])
        if suffix:
            resolved[suffix] = cleaned_value

    if cli_voice_map:
        for slot, voice_id in cli_voice_map.items():
            resolved[_normalize_slot_key(slot)] = voice_id.strip()

    return resolved


def resolve_voice_id(
    voice_profile: str | None,
    *,
    voice_map: Mapping[str, str],
    default_voice_id: str | None,
) -> str:
    """Resolve an ElevenLabs voice ID for a turn's ``voice_profile`` slot."""
    if voice_profile is not None and voice_profile.strip():
        normalized = _normalize_slot_key(voice_profile)
        if normalized in voice_map:
            return voice_map[normalized]
        if normalized.startswith("voice_"):
            short_key = normalized[len("voice_") :]
            if short_key in voice_map:
                return voice_map[short_key]
        if default_voice_id:
            return default_voice_id
        raise ValueError(
            f"No ElevenLabs voice ID configured for voice_profile '{voice_profile}'. "
            "Provide --voice-map, ELEVENLABS_VOICE_<SLOT>, or --default-voice."
        )

    if default_voice_id:
        return default_voice_id
    raise ValueError(
        "Turn is missing voice_profile and no --default-voice / "
        "ELEVENLABS_DEFAULT_VOICE_ID was provided."
    )


def _parse_bool_env(env: Mapping[str, str], key: str, *, default: bool) -> bool:
    raw = env.get(key, "").strip().lower()
    if not raw:
        return default
    if raw in _TRUTHY_VALUES:
        return True
    if raw in _FALSY_VALUES:
        return False
    raise ValueError(
        f"Invalid boolean value '{env[key]}' for {key}. "
        "Expected one of: true, false, 1, 0, yes, no, on, off."
    )


def _parse_float_env(env: Mapping[str, str], key: str) -> float | None:
    raw = env.get(key, "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError as error:
        raise ValueError(f"Invalid float value '{env[key]}' for {key}.") from error


def build_voice_settings(env: Mapping[str, str]) -> dict[str, float]:
    """Build optional ElevenLabs ``voice_settings`` payload from env vars."""
    settings: dict[str, float] = {}
    for env_key, payload_key in _VOICE_SETTING_ENV_MAP:
        value = _parse_float_env(env, env_key)
        if value is not None:
            settings[payload_key] = value
    return settings


def resolve_synthesis_config(
    env: Mapping[str, str],
    *,
    cli_voice_map: Mapping[str, str] | None = None,
    cli_default_voice: str | None = None,
    cli_model_id: str | None = None,
    cli_output_format: str | None = None,
    cli_pause_sec: float | None = None,
    cli_output_filename: str | None = None,
    cli_write_timestamps: bool | None = None,
) -> SynthesisConfig:
    """Resolve synthesis options with precedence: CLI > env > built-in defaults."""
    api_key = env.get("ELEVENLABS_API_KEY", "").strip()
    voice_map = build_voice_map(env, cli_voice_map)
    default_voice_id = (
        (cli_default_voice.strip() if cli_default_voice else "")
        or env.get("ELEVENLABS_DEFAULT_VOICE_ID", "").strip()
        or None
    )
    model_id = (
        (cli_model_id.strip() if cli_model_id else "")
        or env.get("ELEVENLABS_MODEL_ID", "").strip()
        or DEFAULT_MODEL_ID
    )
    output_format = (
        (cli_output_format.strip() if cli_output_format else "")
        or env.get("ELEVENLABS_OUTPUT_FORMAT", "").strip()
        or DEFAULT_OUTPUT_FORMAT
    )
    env_pause_sec = _parse_float_env(env, "ELEVENLABS_PAUSE_SEC")
    pause_sec = (
        cli_pause_sec
        if cli_pause_sec is not None
        else (env_pause_sec if env_pause_sec is not None else DEFAULT_PAUSE_SEC)
    )
    output_filename = (
        (cli_output_filename.strip() if cli_output_filename else "")
        or env.get("ELEVENLABS_OUTPUT_FILENAME", "").strip()
        or DEFAULT_OUTPUT_FILENAME
    )
    write_timestamps = (
        cli_write_timestamps
        if cli_write_timestamps is not None
        else _parse_bool_env(
            env,
            "ELEVENLABS_WRITE_TIMESTAMPS",
            default=DEFAULT_WRITE_TIMESTAMPS,
        )
    )
    return SynthesisConfig(
        api_key=api_key,
        voice_map=voice_map,
        default_voice_id=default_voice_id,
        model_id=model_id,
        output_format=output_format,
        pause_sec=pause_sec,
        output_filename=output_filename,
        write_timestamps=write_timestamps,
        voice_settings=build_voice_settings(env),
    )


def compute_turn_hash(
    *,
    text: str,
    voice_id: str,
    model_id: str,
    output_format: str,
    voice_settings: Mapping[str, float] | None = None,
) -> str:
    """Compute a deterministic SHA-256 content hash for caching a turn MP3."""
    hash_input: dict[str, Any] = {
        "text": text,
        "voice_id": voice_id,
        "model_id": model_id,
        "output_format": output_format,
    }
    if voice_settings:
        hash_input["voice_settings"] = dict(voice_settings)
    canonical = json.dumps(
        hash_input,
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _load_manifest(manifest_path: Path) -> dict[str, dict[str, str]]:
    if not manifest_path.is_file():
        return {}
    raw: Any = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {}
    result: dict[str, dict[str, str]] = {}
    for key, value in raw.items():
        if isinstance(key, str) and isinstance(value, dict):
            result[key] = {
                str(k): str(v) for k, v in value.items() if isinstance(v, str)
            }
    return result


def synthesize_turn(
    *,
    client: HttpPostClient,
    api_key: str,
    voice_id: str,
    text: str,
    model_id: str,
    output_format: str,
    voice_settings: Mapping[str, float] | None = None,
) -> bytes:
    """Call ElevenLabs text-to-speech endpoint for a single turn."""
    encoded_voice = urllib.parse.quote(voice_id, safe="")
    query = urllib.parse.urlencode({"output_format": output_format})
    url = f"{ELEVENLABS_BASE_URL}/{encoded_voice}?{query}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload: dict[str, Any] = {
        "text": text,
        "model_id": model_id,
    }
    if voice_settings:
        payload["voice_settings"] = dict(voice_settings)
    try:
        return client.post_json(url, headers=headers, payload=payload)
    except RuntimeError as error:
        raise RuntimeError(_redact_secret(str(error), api_key)) from error


def probe_audio_duration(audio_path: Path) -> float:
    """Measure audio duration in seconds using ``ffprobe``."""
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin is None:
        raise RuntimeError("ffprobe is required to measure audio duration.")

    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def concat_mp3_files(
    turn_paths: Sequence[Path],
    output_path: Path,
    *,
    pause_sec: float,
) -> None:
    """Concatenate MP3 turn files with a natural silence gap using ``ffmpeg``."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin is None:
        raise RuntimeError("ffmpeg is required to concatenate turn MP3 files.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="concat_audio_") as tmp_dir_raw:
        tmp_dir = Path(tmp_dir_raw)
        segments: list[Path] = []

        if pause_sec > 0 and len(turn_paths) > 1:
            silence_path = tmp_dir / "pause.mp3"
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=44100:cl=mono",
                    "-t",
                    f"{pause_sec:.3f}",
                    "-c:a",
                    "libmp3lame",
                    "-b:a",
                    "128k",
                    str(silence_path),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            for idx, turn_path in enumerate(turn_paths):
                segments.append(turn_path.resolve())
                if idx < len(turn_paths) - 1:
                    segments.append(silence_path.resolve())
        else:
            segments = [turn_path.resolve() for turn_path in turn_paths]

        concat_list_path = tmp_dir / "concat.txt"
        lines = []
        for segment in segments:
            escaped = str(segment).replace("'", "'\\''")
            lines.append(f"file '{escaped}'")
        concat_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        tmp_output = output_path.parent / f".{output_path.name}.tmp.mp3"
        try:
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_list_path),
                    "-c:a",
                    "libmp3lame",
                    "-b:a",
                    "128k",
                    str(tmp_output),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            os.replace(tmp_output, output_path)
        except BaseException:
            tmp_output.unlink(missing_ok=True)
            raise


def calculate_timings(
    turn_orders: Sequence[int],
    turn_durations: Sequence[float],
    *,
    pause_sec: float,
) -> tuple[TurnTiming, ...]:
    """Compute cumulative ``start_sec`` and ``end_sec`` values for turns."""
    cursor = 0.0
    timings: list[TurnTiming] = []
    for idx, (order, duration) in enumerate(
        zip(turn_orders, turn_durations, strict=True)
    ):
        start_sec = round(cursor, 3)
        end_sec = round(cursor + duration, 3)
        timings.append(TurnTiming(order=order, start_sec=start_sec, end_sec=end_sec))
        cursor += duration
        if idx < len(turn_orders) - 1:
            cursor += pause_sec
    return tuple(timings)


def generate_session_audio(
    *,
    session_json_path: Path,
    output_dir: Path,
    api_key: str,
    voice_map: Mapping[str, str],
    default_voice_id: str | None = None,
    model_id: str = DEFAULT_MODEL_ID,
    output_format: str = DEFAULT_OUTPUT_FORMAT,
    pause_sec: float = DEFAULT_PAUSE_SEC,
    output_filename: str = DEFAULT_OUTPUT_FILENAME,
    write_timestamps: bool = DEFAULT_WRITE_TIMESTAMPS,
    voice_settings: Mapping[str, float] | None = None,
    http_client: HttpPostClient | None = None,
    concat_fn: Callable[[Sequence[Path], Path, float], None] | None = None,
    duration_fn: Callable[[Path], float] | None = None,
) -> GenerationSummary:
    """Synthesize cached per-turn MP3s and concatenate them into ``audio.mp3``."""
    if pause_sec < 0:
        raise ValueError("pause_sec must be non-negative.")

    payload: Any = json.loads(session_json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Session JSON must be a top-level object.")

    raw_turns = payload.get("turns")
    if not isinstance(raw_turns, list) or not raw_turns:
        raise ValueError("Session JSON must contain a non-empty 'turns' array.")

    ordered_turns = sorted(raw_turns, key=lambda item: int(item["order"]))
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / CACHE_MANIFEST_FILENAME
    manifest = _load_manifest(manifest_path)

    client: HttpPostClient = (
        http_client if http_client is not None else UrllibPostClient()
    )
    synthesized: list[str] = []
    cached: list[str] = []
    turn_paths: list[Path] = []
    turn_orders: list[int] = []

    for turn in ordered_turns:
        order = int(turn["order"])
        text = str(turn["text"]).strip()
        if not text:
            raise ValueError(f"Turn {order} has empty text.")

        voice_profile_raw = turn.get("voice_profile")
        voice_profile = (
            voice_profile_raw if isinstance(voice_profile_raw, str) else None
        )
        voice_id = resolve_voice_id(
            voice_profile,
            voice_map=voice_map,
            default_voice_id=default_voice_id,
        )

        filename = f"turn_{order:02d}.mp3"
        turn_path = output_dir / filename
        content_hash = compute_turn_hash(
            text=text,
            voice_id=voice_id,
            model_id=model_id,
            output_format=output_format,
            voice_settings=voice_settings,
        )

        existing_entry = manifest.get(filename)
        if (
            turn_path.is_file()
            and existing_entry is not None
            and existing_entry.get("hash") == content_hash
        ):
            cached.append(filename)
        else:
            if not api_key:
                raise ValueError(
                    "ELEVENLABS_API_KEY is required to synthesize uncached turns."
                )
            audio_bytes = synthesize_turn(
                client=client,
                api_key=api_key,
                voice_id=voice_id,
                text=text,
                model_id=model_id,
                output_format=output_format,
                voice_settings=voice_settings,
            )
            _atomic_write_bytes(turn_path, audio_bytes)
            manifest[filename] = {
                "hash": content_hash,
                "voice_id": voice_id,
                "model_id": model_id,
            }
            synthesized.append(filename)

        turn_paths.append(turn_path)
        turn_orders.append(order)

    _atomic_write_json(manifest_path, manifest)

    output_path = output_dir / output_filename
    if concat_fn is not None:
        concat_fn(turn_paths, output_path, pause_sec)
    else:
        concat_mp3_files(turn_paths, output_path, pause_sec=pause_sec)

    timings: tuple[TurnTiming, ...] = ()
    if write_timestamps:
        measure = duration_fn if duration_fn is not None else probe_audio_duration
        durations = [measure(path) for path in turn_paths]
        timings = calculate_timings(turn_orders, durations, pause_sec=pause_sec)
        timing_by_order = {item.order: item for item in timings}
        for turn in raw_turns:
            timing = timing_by_order[int(turn["order"])]
            turn["start_sec"] = timing.start_sec
            turn["end_sec"] = timing.end_sec
        _atomic_write_json(session_json_path, payload)

    return GenerationSummary(
        output_path=output_path,
        synthesized_turns=tuple(synthesized),
        cached_turns=tuple(cached),
        timings=timings,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Synthesize multi-speaker dialogue turns via ElevenLabs into cached "
            "turn MP3s and a single concatenated audio.mp3."
        )
    )
    parser.add_argument(
        "session_json",
        type=Path,
        help="Path to the session content.json file.",
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        nargs="?",
        default=None,
        help=(
            "Directory where turn_XX.mp3 cache files and audio.mp3 are written "
            "(defaults to the parent directory of session_json)."
        ),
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
        help="Map a voice_profile slot to an ElevenLabs voice ID (repeatable).",
    )
    parser.add_argument(
        "--default-voice",
        default=None,
        help="Fallback ElevenLabs voice ID when a turn slot is missing or unmapped.",
    )
    parser.add_argument(
        "--model-id",
        default=None,
        help=(
            "ElevenLabs TTS model ID "
            f"(env: ELEVENLABS_MODEL_ID, default: {DEFAULT_MODEL_ID})."
        ),
    )
    parser.add_argument(
        "--output-format",
        default=None,
        help=(
            "ElevenLabs output format "
            f"(env: ELEVENLABS_OUTPUT_FORMAT, default: {DEFAULT_OUTPUT_FORMAT})."
        ),
    )
    parser.add_argument(
        "--pause-sec",
        type=float,
        default=None,
        help=(
            "Silence duration between turns in seconds "
            f"(env: ELEVENLABS_PAUSE_SEC, default: {DEFAULT_PAUSE_SEC})."
        ),
    )
    parser.add_argument(
        "--output-filename",
        default=None,
        help=(
            "Final merged audio filename "
            f"(env: ELEVENLABS_OUTPUT_FILENAME, default: {DEFAULT_OUTPUT_FILENAME})."
        ),
    )
    parser.add_argument(
        "--write-timestamps",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Write calculated start_sec/end_sec timestamps back into session JSON "
            "(env: ELEVENLABS_WRITE_TIMESTAMPS, default: false)."
        ),
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    http_client: HttpPostClient | None = None,
    concat_fn: Callable[[Sequence[Path], Path, float], None] | None = None,
    duration_fn: Callable[[Path], float] | None = None,
) -> int:
    """CLI entry point for generating session dialogue audio."""
    args = _build_parser().parse_args(argv)
    merged_env = {**load_env_file(args.env_file), **os.environ}
    cli_voice_map = parse_voice_map_entries(args.voice_map)
    config = resolve_synthesis_config(
        merged_env,
        cli_voice_map=cli_voice_map,
        cli_default_voice=args.default_voice,
        cli_model_id=args.model_id,
        cli_output_format=args.output_format,
        cli_pause_sec=args.pause_sec,
        cli_output_filename=args.output_filename,
        cli_write_timestamps=args.write_timestamps,
    )
    output_dir = (
        args.output_dir if args.output_dir is not None else args.session_json.parent
    )

    try:
        summary = generate_session_audio(
            session_json_path=args.session_json,
            output_dir=output_dir,
            api_key=config.api_key,
            voice_map=config.voice_map,
            default_voice_id=config.default_voice_id,
            model_id=config.model_id,
            output_format=config.output_format,
            pause_sec=config.pause_sec,
            output_filename=config.output_filename,
            write_timestamps=config.write_timestamps,
            voice_settings=config.voice_settings,
            http_client=http_client,
            concat_fn=concat_fn,
            duration_fn=duration_fn,
        )
    except Exception as error:
        redacted = _redact_secret(str(error), config.api_key)
        if redacted != str(error):
            raise RuntimeError(redacted) from None
        raise

    print(
        f"Generated {summary.output_path} "
        f"(synthesized: {len(summary.synthesized_turns)}, "
        f"cached: {len(summary.cached_turns)})"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
