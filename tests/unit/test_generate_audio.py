import importlib.util
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.unit

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "generate_audio.py"


def _load_module() -> Any:
    spec = importlib.util.spec_from_file_location("generate_audio", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["generate_audio"] = module
    spec.loader.exec_module(module)
    return module


generate_audio = _load_module()


class FakeHttpClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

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
        text = str(payload["text"])
        return f"MP3:{text}".encode()


def _write_session_json(path: Path, *, second_text: str = "Sounds great!") -> Path:
    data = {
        "session_id": "2026-W52-D01",
        "topic": "Test topic",
        "target_level": "B2",
        "noticing_focus": "Test focus",
        "turns": [
            {
                "order": 1,
                "speaker": "Maya",
                "tone_emotion": "warm",
                "pace": "natural",
                "text": "Could we move the meeting?",
                "slash_reading": "Could we / move the meeting?",
                "cloze_text": "Could we {{c1::move}} the meeting?",
                "voice_profile": "voice_slot_A",
            },
            {
                "order": 2,
                "speaker": "Liam",
                "tone_emotion": "calm",
                "pace": "natural",
                "text": second_text,
                "slash_reading": "Sounds great!",
                "cloze_text": "{{c1::Sounds great}}!",
                "voice_profile": "voice_slot_B",
            },
        ],
        "speaking_prompt": "Respond politely.",
        "writing_prompt": "Write a confirmation.",
        "wcf_focus": "Modals",
        "anki_candidates": [],
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def _fake_concat(paths: Sequence[Path], output_path: Path, pause_sec: float) -> None:
    joined = b"|".join(path.read_bytes() for path in paths)
    output_path.write_bytes(f"PAUSE={pause_sec}:".encode() + joined)


def test_voice_map_and_env_file_resolution(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "# comment",
                "ELEVENLABS_API_KEY='test-key'",
                "ELEVENLABS_VOICE_SLOT_A=voice-from-env-a",
                'ELEVENLABS_VOICE_VOICE_SLOT_B="voice-from-env-b"',
            ]
        ),
        encoding="utf-8",
    )

    loaded_env = generate_audio.load_env_file(env_file)
    assert loaded_env["ELEVENLABS_API_KEY"] == "test-key"

    voice_map = generate_audio.build_voice_map(
        loaded_env,
        generate_audio.parse_voice_map_entries(["voice_slot_B=override-b"]),
    )
    assert (
        generate_audio.resolve_voice_id(
            "voice_slot_A", voice_map=voice_map, default_voice_id=None
        )
        == "voice-from-env-a"
    )
    assert (
        generate_audio.resolve_voice_id(
            "voice_slot_B", voice_map=voice_map, default_voice_id=None
        )
        == "override-b"
    )

    with pytest.raises(ValueError, match="voice_profile"):
        generate_audio.resolve_voice_id(
            "unknown_slot", voice_map=voice_map, default_voice_id=None
        )

    assert (
        generate_audio.resolve_voice_id(
            "unknown_slot", voice_map=voice_map, default_voice_id="fallback-id"
        )
        == "fallback-id"
    )


def test_generate_session_audio_caches_by_hash_and_resynthesizes_changed_turns(
    tmp_path: Path,
) -> None:
    session_json = _write_session_json(tmp_path / "content.json")
    output_dir = tmp_path / "audio_out"
    client = FakeHttpClient()
    voice_map = {"voice_slot_a": "id-A", "voice_slot_b": "id-B"}

    first = generate_audio.generate_session_audio(
        session_json_path=session_json,
        output_dir=output_dir,
        api_key="fake-api-key",
        voice_map=voice_map,
        pause_sec=0.5,
        write_timestamps=True,
        http_client=client,
        concat_fn=_fake_concat,
        duration_fn=lambda path: 2.0 if path.name == "turn_01.mp3" else 1.5,
    )

    assert first.synthesized_turns == ("turn_01.mp3", "turn_02.mp3")
    assert first.cached_turns == ()
    assert len(client.calls) == 2
    assert client.calls[0]["headers"]["xi-api-key"] == "fake-api-key"
    assert "/id-A?" in client.calls[0]["url"]
    assert "/id-B?" in client.calls[1]["url"]
    assert (output_dir / "turn_01.mp3").is_file()
    assert (output_dir / "turn_02.mp3").is_file()
    assert (output_dir / "audio.mp3").read_bytes() == (
        b"PAUSE=0.5:MP3:Could we move the meeting?|MP3:Sounds great!"
    )

    updated = json.loads(session_json.read_text(encoding="utf-8"))
    assert updated["turns"][0]["start_sec"] == 0.0
    assert updated["turns"][0]["end_sec"] == 2.0
    assert updated["turns"][1]["start_sec"] == 2.5
    assert updated["turns"][1]["end_sec"] == 4.0

    # Re-run unchanged: zero additional HTTP calls.
    second = generate_audio.generate_session_audio(
        session_json_path=session_json,
        output_dir=output_dir,
        api_key="fake-api-key",
        voice_map=voice_map,
        pause_sec=0.5,
        http_client=client,
        concat_fn=_fake_concat,
    )
    assert second.synthesized_turns == ()
    assert second.cached_turns == ("turn_01.mp3", "turn_02.mp3")
    assert len(client.calls) == 2

    # Edit only turn 2: only turn 2 is re-synthesized.
    _write_session_json(session_json, second_text="Works for me!")
    third = generate_audio.generate_session_audio(
        session_json_path=session_json,
        output_dir=output_dir,
        api_key="fake-api-key",
        voice_map=voice_map,
        pause_sec=0.5,
        http_client=client,
        concat_fn=_fake_concat,
    )
    assert third.synthesized_turns == ("turn_02.mp3",)
    assert third.cached_turns == ("turn_01.mp3",)
    assert len(client.calls) == 3
    assert client.calls[2]["payload"]["text"] == "Works for me!"
    assert (output_dir / "audio.mp3").read_bytes() == (
        b"PAUSE=0.5:MP3:Could we move the meeting?|MP3:Works for me!"
    )


def test_generate_session_audio_requires_api_key_for_uncached_turn(
    tmp_path: Path,
) -> None:
    session_json = _write_session_json(tmp_path / "content.json")

    with pytest.raises(ValueError, match="ELEVENLABS_API_KEY"):
        generate_audio.generate_session_audio(
            session_json_path=session_json,
            output_dir=tmp_path / "out",
            api_key="",
            voice_map={"voice_slot_a": "id-A", "voice_slot_b": "id-B"},
            http_client=FakeHttpClient(),
            concat_fn=_fake_concat,
        )


def test_calculate_timings_accounts_for_pauses() -> None:
    timings = generate_audio.calculate_timings(
        [1, 2, 3],
        [1.25, 2.0, 0.75],
        pause_sec=0.5,
    )
    assert [(t.order, t.start_sec, t.end_sec) for t in timings] == [
        (1, 0.0, 1.25),
        (2, 1.75, 3.75),
        (3, 4.25, 5.0),
    ]
