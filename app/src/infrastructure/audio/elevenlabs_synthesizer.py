"""ElevenLabs TTS audio synthesis adapter implementing AudioSynthesizer."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Final, Protocol

from application.errors import AudioConfigurationError, AudioSynthesisError
from application.ports.audio import SynthesizedAudio
from domain import StudyMaterial, strip_audio_tags
from infrastructure.config.settings import (
    DEFAULT_ELEVENLABS_MODEL_ID,
    DEFAULT_ELEVENLABS_OUTPUT_FORMAT,
    DEFAULT_ELEVENLABS_PAUSE_SEC,
    Settings,
)
from infrastructure.logging import REDACTED

logger = logging.getLogger(__name__)

# Per-turn Text-to-Speech preserves artifacts/audio_parts/turn_XX.mp3,
# deterministic pause gaps (ELEVENLABS_PAUSE_SEC), and legacy fallback models.
ELEVENLABS_BASE_URL: Final[str] = "https://api.elevenlabs.io/v1/text-to-speech"

# Verified ElevenLabs model IDs that interpret inline [...] Audio Tags.
# Models outside this allowlist (e.g. eleven_multilingual_v2,
# eleven_flash_v2_5, eleven_turbo_v2_5) speak bracketed text literally.
AUDIO_TAG_SUPPORTED_MODELS: Final[frozenset[str]] = frozenset(
    {
        "eleven_v4",
        "eleven_v4_turbo",
        "eleven_v3",
        "eleven_v3_conversational",
    }
)
# Verified v3/v4 voice_settings incompatibilities: style and speed are legacy
# v2/v2.5 controls; v3 models also restrict stability to discrete presets.
_UNSUPPORTED_TAG_MODEL_VOICE_SETTINGS: Final[frozenset[str]] = frozenset(
    {
        "style",
        "speed",
    }
)
_DISCRETE_STABILITY_MODELS: Final[frozenset[str]] = frozenset(
    {
        "eleven_v3",
        "eleven_v3_conversational",
    }
)
_DISCRETE_STABILITY_VALUES: Final[tuple[float, float, float]] = (0.0, 0.5, 1.0)


def model_supports_audio_tags(model_id: str) -> bool:
    """Return whether ``model_id`` supports ElevenLabs inline Audio Tags."""
    return model_id.strip().lower() in AUDIO_TAG_SUPPORTED_MODELS


def prepare_text_for_model(text: str, model_id: str) -> str:
    """Preserve inline Audio Tags for capable models; strip them otherwise."""
    if model_supports_audio_tags(model_id):
        return text.strip()
    return strip_audio_tags(text)


def filter_voice_settings_for_model(
    model_id: str,
    voice_settings: Mapping[str, float] | None,
) -> dict[str, float]:
    """Return model-compatible ``voice_settings`` overrides.

    For Audio-Tag-capable models (``eleven_v4*``, ``eleven_v3*``), removes
    unsupported ``style`` and ``speed`` keys so legacy ``.env`` settings do not
    cause HTTP 400/422 errors. For ``eleven_v3*``, snaps continuous
    ``stability`` values to the nearest discrete preset (``0.0``, ``0.5``, or
    ``1.0``).
    """
    if not voice_settings:
        return {}

    normalized_model = model_id.strip().lower()
    if not model_supports_audio_tags(normalized_model):
        return dict(voice_settings)

    filtered: dict[str, float] = {}
    ignored_keys: list[str] = []
    for key, value in voice_settings.items():
        if key in _UNSUPPORTED_TAG_MODEL_VOICE_SETTINGS:
            ignored_keys.append(key)
            continue
        filtered[key] = value

    if ignored_keys:
        logger.warning(
            "Ignoring unsupported voice_settings keys for model "
            f"'{model_id}': {', '.join(sorted(ignored_keys))}"
        )

    if normalized_model in _DISCRETE_STABILITY_MODELS and "stability" in filtered:
        raw_stability = filtered["stability"]
        snapped = min(
            _DISCRETE_STABILITY_VALUES,
            key=lambda candidate: (abs(raw_stability - candidate), candidate),
        )
        if snapped != raw_stability:
            logger.warning(
                f"Snapping stability from {raw_stability} to discrete preset "
                f"{snapped} for model '{model_id}'"
            )
            filtered["stability"] = snapped

    return filtered


def redact_secret(text: str, secret: str) -> str:
    """Replace any occurrence of a non-empty secret value in text."""
    if not secret:
        return text
    return text.replace(secret, REDACTED)


def normalize_slot_key(raw: str) -> str:
    """Normalize a voice profile slot key for case-insensitive lookups."""
    return raw.strip().lower().replace("-", "_").replace(" ", "_")


def resolve_voice_id(
    voice_profile: str | None,
    *,
    voice_map: Mapping[str, str],
    default_voice_id: str | None,
) -> str:
    """Resolve an ElevenLabs voice ID for a turn's ``voice_profile`` slot.

    Supports both full slot names (``voice_slot_A``) and shortened env suffixes
    (``slot_A``), falling back to ``default_voice_id`` when configured.

    Raises:
        AudioConfigurationError: If no matching slot or fallback voice exists.
    """
    normalized_map = {
        normalize_slot_key(key): value.strip()
        for key, value in voice_map.items()
        if value.strip()
    }
    fallback = default_voice_id.strip() if default_voice_id else ""

    if voice_profile is not None and voice_profile.strip():
        normalized = normalize_slot_key(voice_profile)
        candidates = [normalized]
        if normalized.startswith("voice_"):
            candidates.append(normalized[len("voice_") :])
        else:
            candidates.append(f"voice_{normalized}")
        for candidate in candidates:
            if candidate in normalized_map:
                return normalized_map[candidate]
        if fallback:
            return fallback
        raise AudioConfigurationError(
            f"No ElevenLabs voice ID configured for voice_profile '{voice_profile}'. "
            "Set ELEVENLABS_VOICE_SLOT_A through ELEVENLABS_VOICE_SLOT_D, or "
            "ELEVENLABS_DEFAULT_VOICE_ID in .env."
        )

    if fallback:
        return fallback
    raise AudioConfigurationError(
        "Turn is missing voice_profile and ELEVENLABS_DEFAULT_VOICE_ID is not set."
    )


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
            raise AudioSynthesisError(
                f"ElevenLabs API returned HTTP {error.code}{detail}"
            ) from error
        except urllib.error.URLError as error:
            raise AudioSynthesisError(
                f"Failed to reach ElevenLabs API: {error.reason}"
            ) from error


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
    prepared_text = prepare_text_for_model(text, model_id)
    if not prepared_text:
        raise AudioSynthesisError(
            "Cannot synthesize empty text after stripping Audio Tags."
        )

    effective_voice_settings = filter_voice_settings_for_model(model_id, voice_settings)
    encoded_voice = urllib.parse.quote(voice_id, safe="")
    query = urllib.parse.urlencode({"output_format": output_format})
    url = f"{ELEVENLABS_BASE_URL}/{encoded_voice}?{query}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload: dict[str, Any] = {
        "text": prepared_text,
        "model_id": model_id,
    }
    if effective_voice_settings:
        payload["voice_settings"] = effective_voice_settings
    try:
        audio_bytes = client.post_json(url, headers=headers, payload=payload)
    except AudioSynthesisError as error:
        raise AudioSynthesisError(redact_secret(str(error), api_key)) from None
    except Exception as error:
        raise AudioSynthesisError(
            redact_secret(f"ElevenLabs synthesis failed: {error}", api_key)
        ) from None

    if not audio_bytes:
        raise AudioSynthesisError("ElevenLabs API returned an empty audio payload.")
    return audio_bytes


def concat_mp3_files(
    turn_paths: Sequence[Path],
    output_path: Path,
    *,
    pause_sec: float,
) -> None:
    """Concatenate MP3 turn files with optional silence gaps via ``ffmpeg``."""
    if not turn_paths:
        raise AudioSynthesisError("Cannot concatenate an empty list of audio turns.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if len(turn_paths) == 1:
        shutil.copyfile(turn_paths[0], output_path)
        return

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin is None:
        raise AudioSynthesisError(
            "ffmpeg is required to concatenate multi-turn MP3 files."
        )

    with tempfile.TemporaryDirectory(prefix="concat_audio_") as tmp_dir_raw:
        tmp_dir = Path(tmp_dir_raw)
        segments: list[Path] = []

        if pause_sec > 0:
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


class ElevenLabsAudioSynthesizer:
    """Synthesize monologue or dialogue study materials using ElevenLabs TTS."""

    def __init__(
        self,
        *,
        api_key: str | None,
        voice_map: Mapping[str, str] | None = None,
        default_voice_id: str | None = None,
        model_id: str = DEFAULT_ELEVENLABS_MODEL_ID,
        output_format: str = DEFAULT_ELEVENLABS_OUTPUT_FORMAT,
        pause_sec: float = DEFAULT_ELEVENLABS_PAUSE_SEC,
        voice_settings: Mapping[str, float] | None = None,
        http_client: HttpPostClient | None = None,
        concat_fn: Callable[[Sequence[Path], Path, float], None] | None = None,
    ) -> None:
        """Configure ElevenLabs credentials, defaults, and injectable collaborators."""
        self._api_key = (api_key or "").strip()
        self._voice_map = {
            normalize_slot_key(k): v.strip()
            for k, v in (voice_map or {}).items()
            if v.strip()
        }
        self._default_voice_id = (
            default_voice_id.strip() if default_voice_id else None
        ) or None
        self._model_id = model_id.strip() or DEFAULT_ELEVENLABS_MODEL_ID
        self._output_format = output_format.strip() or DEFAULT_ELEVENLABS_OUTPUT_FORMAT
        self._pause_sec = pause_sec
        self._voice_settings = dict(voice_settings) if voice_settings else {}
        self._http_client: HttpPostClient = (
            http_client if http_client is not None else UrllibPostClient()
        )
        self._concat_fn = concat_fn

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        extra_voice_map: Mapping[str, str] | None = None,
        default_voice_id: str | None = None,
        model_id: str | None = None,
        output_format: str | None = None,
        pause_sec: float | None = None,
        http_client: HttpPostClient | None = None,
        concat_fn: Callable[[Sequence[Path], Path, float], None] | None = None,
    ) -> ElevenLabsAudioSynthesizer:
        """Build an adapter instance from runtime :class:`Settings` defaults."""
        api_key = (
            settings.elevenlabs_api_key.get_secret_value().strip()
            if settings.elevenlabs_api_key is not None
            else None
        )
        merged_voice_map = settings.elevenlabs_voice_map()
        if extra_voice_map:
            for slot, voice_id in extra_voice_map.items():
                if voice_id.strip():
                    merged_voice_map[normalize_slot_key(slot)] = voice_id.strip()

        return cls(
            api_key=api_key,
            voice_map=merged_voice_map,
            default_voice_id=default_voice_id or settings.elevenlabs_default_voice_id,
            model_id=model_id or settings.elevenlabs_model_id,
            output_format=output_format or settings.elevenlabs_output_format,
            pause_sec=pause_sec
            if pause_sec is not None
            else settings.elevenlabs_pause_sec,
            voice_settings=settings.elevenlabs_voice_settings(),
            http_client=http_client,
            concat_fn=concat_fn,
        )

    def synthesize(self, material: StudyMaterial) -> SynthesizedAudio:
        """Synthesize all ordered turns, returning merged MP3 and partial clips."""
        if not self._api_key:
            raise AudioConfigurationError(
                "ELEVENLABS_API_KEY is not configured. "
                "Set it in .env to generate audio bundles."
            )
        if self._pause_sec < 0:
            raise AudioConfigurationError("ELEVENLABS_PAUSE_SEC must be non-negative.")

        ordered_turns = material.ordered_turns
        supports_audio_tags = model_supports_audio_tags(self._model_id)
        logger.info(
            "Synthesizing study material audio "
            f"(turns={len(ordered_turns)}, model={self._model_id}, "
            f"format={self._output_format}, audio_tags={supports_audio_tags})"
        )

        with tempfile.TemporaryDirectory(prefix="study_audio_") as tmp_dir_raw:
            tmp_dir = Path(tmp_dir_raw)
            turn_paths: list[Path] = []
            turn_clips: list[tuple[str, bytes]] = []

            for turn in ordered_turns:
                voice_id = resolve_voice_id(
                    turn.voice_profile,
                    voice_map=self._voice_map,
                    default_voice_id=self._default_voice_id,
                )
                prepared_text = prepare_text_for_model(turn.audio_text, self._model_id)
                if not prepared_text and turn.tts_text is not None:
                    prepared_text = prepare_text_for_model(turn.text, self._model_id)
                if not prepared_text:
                    raise AudioSynthesisError(
                        f"Turn {turn.order} has no speakable text remaining "
                        "after stripping Audio Tags."
                    )
                audio_bytes = synthesize_turn(
                    client=self._http_client,
                    api_key=self._api_key,
                    voice_id=voice_id,
                    text=prepared_text,
                    model_id=self._model_id,
                    output_format=self._output_format,
                    voice_settings=self._voice_settings,
                )
                clip_name = f"turn_{turn.order:02d}.mp3"
                turn_path = tmp_dir / clip_name
                turn_path.write_bytes(audio_bytes)
                turn_paths.append(turn_path)
                turn_clips.append((clip_name, audio_bytes))

            output_path = tmp_dir / "audio.mp3"
            try:
                if self._concat_fn is not None:
                    self._concat_fn(turn_paths, output_path, self._pause_sec)
                else:
                    concat_mp3_files(
                        turn_paths,
                        output_path,
                        pause_sec=self._pause_sec,
                    )
            except AudioSynthesisError as error:
                raise AudioSynthesisError(
                    redact_secret(str(error), self._api_key)
                ) from None
            except (subprocess.CalledProcessError, OSError) as error:
                raise AudioSynthesisError(
                    redact_secret(
                        f"Failed to concatenate turn audio: {error}",
                        self._api_key,
                    )
                ) from None

            return SynthesizedAudio(
                merged_mp3=output_path.read_bytes(),
                turn_clips=tuple(turn_clips),
            )
