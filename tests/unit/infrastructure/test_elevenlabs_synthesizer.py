import json
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from application.errors import AudioConfigurationError, AudioSynthesisError
from domain import DialogueTurn, StudyMaterial
from infrastructure.audio import (
    ElevenLabsAudioSynthesizer,
    resolve_voice_id,
)
from infrastructure.config.settings import Settings, get_settings
from infrastructure.logging import REDACTED, configure_logging

pytestmark = pytest.mark.unit


class FakeHttpClient:
    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._fail_with = fail_with

    def post_json(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
    ) -> bytes:
        self.calls.append(
            {"url": url, "headers": dict(headers), "payload": dict(payload)}
        )
        if self._fail_with is not None:
            raise self._fail_with
        return f"MP3:{payload['text']}".encode()


def _dialogue_material() -> StudyMaterial:
    return StudyMaterial(
        topic="Cross-generational sprint review",
        target_level="B2",
        noticing_focus="Hedging",
        turns=(
            DialogueTurn(
                order=2,
                speaker="David",
                text="Sounds good.",
                slash_reading="Sounds good.",
                cloze_text="{{c1::Sounds good}}.",
                voice_profile="voice_slot_C",
            ),
            DialogueTurn(
                order=1,
                speaker="Maya",
                text="Could we push the demo back?",
                slash_reading="Could we / push the demo back?",
                cloze_text="Could we {{c1::push the demo back}}?",
                voice_profile="voice_slot_B",
            ),
            DialogueTurn(
                order=3,
                speaker="Elena",
                text="Let's confirm the scope today.",
                slash_reading="Let's confirm / the scope today.",
                cloze_text="Let's {{c1::confirm the scope}} today.",
                voice_profile="voice_slot_D",
            ),
        ),
    )


def _monologue_material() -> StudyMaterial:
    return StudyMaterial(
        topic="Daily habits",
        target_level="B1",
        turns=(
            DialogueTurn(
                order=1,
                speaker="Narrator",
                text="Small steps compound quickly.",
                slash_reading="Small steps / compound quickly.",
                cloze_text="Small steps {{c1::compound}} quickly.",
                voice_profile=None,
            ),
        ),
    )


def _fake_concat(paths: Sequence[Path], output_path: Path, pause_sec: float) -> None:
    joined = b"|".join(path.read_bytes() for path in paths)
    output_path.write_bytes(f"PAUSE={pause_sec}:".encode() + joined)


def test_synthesize_dialogue_maps_slots_a_to_d_and_returns_turn_clips() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        ELEVENLABS_API_KEY="sk_test_secret_123",
        ELEVENLABS_VOICE_SLOT_A="voice-a",
        ELEVENLABS_VOICE_SLOT_B="voice-b",
        ELEVENLABS_VOICE_SLOT_C="voice-c",
        ELEVENLABS_VOICE_SLOT_D="voice-d",
        ELEVENLABS_DEFAULT_VOICE_ID="voice-default",
        ELEVENLABS_MODEL_ID="eleven_multilingual_v2",
        ELEVENLABS_OUTPUT_FORMAT="mp3_44100_128",
        ELEVENLABS_PAUSE_SEC=0.5,
        ELEVENLABS_STABILITY=0.4,
        ELEVENLABS_SPEED=1.05,
    )
    client = FakeHttpClient()
    seen_tmp_paths: list[Path] = []

    def tracking_concat(
        paths: Sequence[Path],
        output_path: Path,
        pause_sec: float,
    ) -> None:
        seen_tmp_paths.extend(paths)
        _fake_concat(paths, output_path, pause_sec)

    synthesizer = ElevenLabsAudioSynthesizer.from_settings(
        settings,
        http_client=client,
        concat_fn=tracking_concat,
    )

    result = synthesizer.synthesize(_dialogue_material())

    assert result.merged_mp3 == (
        b"PAUSE=0.5:MP3:Could we push the demo back?|MP3:Sounds good.|"
        b"MP3:Let's confirm the scope today."
    )
    assert result.turn_clips == (
        ("turn_01.mp3", b"MP3:Could we push the demo back?"),
        ("turn_02.mp3", b"MP3:Sounds good."),
        ("turn_03.mp3", b"MP3:Let's confirm the scope today."),
    )
    assert len(client.calls) == 3
    assert "/voice-b?" in client.calls[0]["url"]
    assert "/voice-c?" in client.calls[1]["url"]
    assert "/voice-d?" in client.calls[2]["url"]
    assert client.calls[0]["headers"]["xi-api-key"] == "sk_test_secret_123"
    assert client.calls[0]["payload"]["model_id"] == "eleven_multilingual_v2"
    assert client.calls[0]["payload"]["voice_settings"] == {
        "stability": 0.4,
        "speed": 1.05,
    }
    assert seen_tmp_paths
    assert all(not path.exists() for path in seen_tmp_paths)


def test_synthesize_monologue_falls_back_to_default_voice_without_ffmpeg() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        ELEVENLABS_API_KEY="sk_test_secret_mono",
        ELEVENLABS_DEFAULT_VOICE_ID="voice-default",
    )
    client = FakeHttpClient()
    synthesizer = ElevenLabsAudioSynthesizer.from_settings(
        settings,
        http_client=client,
    )

    result = synthesizer.synthesize(_monologue_material())

    assert result.merged_mp3 == b"MP3:Small steps compound quickly."
    assert result.turn_clips == (("turn_01.mp3", b"MP3:Small steps compound quickly."),)
    assert len(client.calls) == 1
    assert "/voice-default?" in client.calls[0]["url"]


def test_resolve_voice_id_supports_slots_a_to_d_and_default_fallback() -> None:
    assert (
        resolve_voice_id(
            "voice_slot_A",
            voice_map={"voice_slot_a": "id-a"},
            default_voice_id=None,
        )
        == "id-a"
    )
    assert (
        resolve_voice_id(
            "voice_slot_D",
            voice_map={"slot_d": "id-d"},
            default_voice_id=None,
        )
        == "id-d"
    )
    assert (
        resolve_voice_id(
            "voice_slot_C",
            voice_map={"voice_slot_a": "id-a"},
            default_voice_id="fallback-id",
        )
        == "fallback-id"
    )

    with pytest.raises(AudioConfigurationError, match="voice_slot_C"):
        resolve_voice_id(
            "voice_slot_C",
            voice_map={"voice_slot_a": "id-a"},
            default_voice_id=None,
        )


def test_missing_api_key_raises_actionable_configuration_error() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        ELEVENLABS_API_KEY=None,
        ELEVENLABS_DEFAULT_VOICE_ID="voice-default",
    )
    client = FakeHttpClient()
    synthesizer = ElevenLabsAudioSynthesizer.from_settings(
        settings,
        http_client=client,
    )

    with pytest.raises(AudioConfigurationError, match="ELEVENLABS_API_KEY"):
        synthesizer.synthesize(_monologue_material())
    assert client.calls == []


def test_synthesis_errors_and_logs_never_leak_api_key(
    capsys: pytest.CaptureFixture[str],
) -> None:
    secret = "sk_super_secret_elevenlabs_token_xyz"
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        APP_ENV="development",
        LOG_LEVEL="DEBUG",
        ELEVENLABS_API_KEY=secret,
        ELEVENLABS_DEFAULT_VOICE_ID="voice-default",
    )
    root_logger = logging.getLogger()
    previous_handlers = list(root_logger.handlers)
    previous_level = root_logger.level
    get_settings.cache_clear()
    try:
        configure_logging(settings)
        client = FakeHttpClient(
            fail_with=AudioSynthesisError(f"HTTP 401 with key {secret}")
        )
        synthesizer = ElevenLabsAudioSynthesizer.from_settings(
            settings,
            http_client=client,
        )

        with pytest.raises(AudioSynthesisError) as exc_info:
            synthesizer.synthesize(_monologue_material())

        assert secret not in str(exc_info.value)
        assert REDACTED in str(exc_info.value)

        log_output = capsys.readouterr().out
        assert secret not in log_output
        parsed = [json.loads(line) for line in log_output.splitlines() if line.strip()]
        assert len(parsed) == 1
        assert "Synthesizing study material audio" in parsed[0]["message"]
    finally:
        root_logger.handlers[:] = previous_handlers
        root_logger.setLevel(previous_level)
        get_settings.cache_clear()


def test_empty_audio_response_raises_synthesis_error() -> None:
    class EmptyHttpClient:
        def post_json(
            self,
            url: str,
            *,
            headers: Mapping[str, str],
            payload: Mapping[str, Any],
        ) -> bytes:
            return b""

    synthesizer = ElevenLabsAudioSynthesizer(
        api_key="sk_test",
        default_voice_id="voice-default",
        http_client=EmptyHttpClient(),
    )

    with pytest.raises(AudioSynthesisError, match="empty audio payload"):
        synthesizer.synthesize(_monologue_material())
