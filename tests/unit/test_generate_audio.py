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


def test_main_loads_env_defaults_and_infers_output_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for key in list(generate_audio._VOICE_SETTING_ENV_MAP):
        monkeypatch.delenv(key[0], raising=False)
    for key in (
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_SLOT_A",
        "ELEVENLABS_VOICE_SLOT_B",
        "ELEVENLABS_DEFAULT_VOICE_ID",
        "ELEVENLABS_MODEL_ID",
        "ELEVENLABS_OUTPUT_FORMAT",
        "ELEVENLABS_PAUSE_SEC",
        "ELEVENLABS_OUTPUT_FILENAME",
        "ELEVENLABS_WRITE_TIMESTAMPS",
    ):
        monkeypatch.delenv(key, raising=False)

    session_dir = tmp_path / "session_dir"
    session_dir.mkdir()
    session_json = _write_session_json(session_dir / "content.json")
    env_file = tmp_path / ".env"
    secret_key = "super-secret-elevenlabs-key"
    env_file.write_text(
        "\n".join(
            [
                f"ELEVENLABS_API_KEY={secret_key}",
                "ELEVENLABS_VOICE_SLOT_A=env-voice-a",
                "ELEVENLABS_VOICE_SLOT_B=env-voice-b",
                "ELEVENLABS_MODEL_ID=eleven_flash_v2_5",
                "ELEVENLABS_OUTPUT_FORMAT=mp3_22050_32",
                "ELEVENLABS_PAUSE_SEC=0.75",
                "ELEVENLABS_OUTPUT_FILENAME=dialogue.mp3",
                "ELEVENLABS_WRITE_TIMESTAMPS=true",
                "ELEVENLABS_STABILITY=0.45",
                "ELEVENLABS_SIMILARITY_BOOST=0.8",
                "ELEVENLABS_STYLE=0.1",
                "ELEVENLABS_SPEED=0.95",
            ]
        ),
        encoding="utf-8",
    )

    client = FakeHttpClient()
    exit_code = generate_audio.main(
        [str(session_json), "--env-file", str(env_file)],
        http_client=client,
        concat_fn=_fake_concat,
        duration_fn=lambda path: 1.5 if path.name == "turn_01.mp3" else 1.0,
    )

    assert exit_code == 0
    captured = capsys.readouterr()
    assert secret_key not in captured.out
    assert secret_key not in captured.err

    output_path = session_dir / "dialogue.mp3"
    assert output_path.is_file()
    assert output_path.read_bytes().startswith(b"PAUSE=0.75:")
    assert len(client.calls) == 2
    assert "/env-voice-a?" in client.calls[0]["url"]
    assert "output_format=mp3_22050_32" in client.calls[0]["url"]
    assert client.calls[0]["payload"]["model_id"] == "eleven_flash_v2_5"
    assert client.calls[0]["payload"]["voice_settings"] == {
        "stability": 0.45,
        "similarity_boost": 0.8,
        "style": 0.1,
        "speed": 0.95,
    }
    updated = json.loads(session_json.read_text(encoding="utf-8"))
    assert updated["turns"][0]["start_sec"] == 0.0
    assert updated["turns"][0]["end_sec"] == 1.5
    assert updated["turns"][1]["start_sec"] == 2.25
    assert updated["turns"][1]["end_sec"] == 3.25


def test_cli_flags_override_env_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_MODEL_ID", raising=False)
    monkeypatch.delenv("ELEVENLABS_OUTPUT_FORMAT", raising=False)
    monkeypatch.delenv("ELEVENLABS_PAUSE_SEC", raising=False)
    monkeypatch.delenv("ELEVENLABS_OUTPUT_FILENAME", raising=False)
    monkeypatch.delenv("ELEVENLABS_WRITE_TIMESTAMPS", raising=False)

    session_dir = tmp_path / "session_dir"
    session_dir.mkdir()
    session_json = _write_session_json(session_dir / "content.json")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "ELEVENLABS_API_KEY=env-key",
                "ELEVENLABS_VOICE_SLOT_A=env-voice-a",
                "ELEVENLABS_VOICE_SLOT_B=env-voice-b",
                "ELEVENLABS_MODEL_ID=env-model",
                "ELEVENLABS_OUTPUT_FORMAT=mp3_22050_32",
                "ELEVENLABS_PAUSE_SEC=0.9",
                "ELEVENLABS_OUTPUT_FILENAME=env.mp3",
                "ELEVENLABS_WRITE_TIMESTAMPS=true",
            ]
        ),
        encoding="utf-8",
    )

    client = FakeHttpClient()
    custom_out = tmp_path / "custom_out"
    exit_code = generate_audio.main(
        [
            str(session_json),
            str(custom_out),
            "--env-file",
            str(env_file),
            "--voice-map",
            "voice_slot_A=cli-voice-a",
            "--model-id",
            "cli-model",
            "--output-format",
            "mp3_44100_192",
            "--pause-sec",
            "0.25",
            "--output-filename",
            "override.mp3",
            "--no-write-timestamps",
        ],
        http_client=client,
        concat_fn=_fake_concat,
    )

    assert exit_code == 0
    override_path = custom_out / "override.mp3"
    assert override_path.is_file()
    assert override_path.read_bytes().startswith(b"PAUSE=0.25:")
    assert "/cli-voice-a?" in client.calls[0]["url"]
    assert "/env-voice-b?" in client.calls[1]["url"]
    assert "output_format=mp3_44100_192" in client.calls[0]["url"]
    assert client.calls[0]["payload"]["model_id"] == "cli-model"
    assert "voice_settings" not in client.calls[0]["payload"]
    updated = json.loads(session_json.read_text(encoding="utf-8"))
    assert "start_sec" not in updated["turns"][0]


def test_secret_api_key_is_redacted_in_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_key = "el-very-secret-token-999"
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)

    class FailingClient:
        def post_json(
            self,
            url: str,
            *,
            headers: Mapping[str, str],
            payload: Mapping[str, Any],
        ) -> bytes:
            raise RuntimeError(f"Bad request echoing key {secret_key}")

    session_json = _write_session_json(tmp_path / "content.json")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                f"ELEVENLABS_API_KEY={secret_key}",
                "ELEVENLABS_DEFAULT_VOICE_ID=fallback",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError) as exc_info:
        generate_audio.main(
            [str(session_json), "--env-file", str(env_file)],
            http_client=FailingClient(),
            concat_fn=_fake_concat,
        )

    assert secret_key not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


def test_resolve_synthesis_config_rejects_invalid_env_values() -> None:
    with pytest.raises(ValueError, match="ELEVENLABS_PAUSE_SEC"):
        generate_audio.resolve_synthesis_config({"ELEVENLABS_PAUSE_SEC": "abc"})
    with pytest.raises(ValueError, match="ELEVENLABS_WRITE_TIMESTAMPS"):
        generate_audio.resolve_synthesis_config(
            {"ELEVENLABS_WRITE_TIMESTAMPS": "maybe"}
        )
    with pytest.raises(ValueError, match="ELEVENLABS_STABILITY"):
        generate_audio.resolve_synthesis_config({"ELEVENLABS_STABILITY": "bad"})


def test_voice_settings_change_invalidates_turn_cache(tmp_path: Path) -> None:
    session_json = _write_session_json(tmp_path / "content.json")
    output_dir = tmp_path / "audio_out"
    client = FakeHttpClient()
    voice_map = {"voice_slot_a": "id-A", "voice_slot_b": "id-B"}

    generate_audio.generate_session_audio(
        session_json_path=session_json,
        output_dir=output_dir,
        api_key="key",
        voice_map=voice_map,
        voice_settings={"stability": 0.5},
        http_client=client,
        concat_fn=_fake_concat,
    )
    assert len(client.calls) == 2

    second = generate_audio.generate_session_audio(
        session_json_path=session_json,
        output_dir=output_dir,
        api_key="key",
        voice_map=voice_map,
        voice_settings={"stability": 0.8},
        http_client=client,
        concat_fn=_fake_concat,
    )
    assert second.synthesized_turns == ("turn_01.mp3", "turn_02.mp3")
    assert len(client.calls) == 4
