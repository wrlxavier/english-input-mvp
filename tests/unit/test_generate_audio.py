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
        return f"MP3:{payload['text']}".encode()


def _fake_concat(paths: Sequence[Path], output_path: Path, pause_sec: float) -> None:
    joined = b"|".join(path.read_bytes() for path in paths)
    output_path.write_bytes(f"PAUSE={pause_sec}:".encode() + joined)


def test_parse_voice_map_entries_validates_format() -> None:
    assert generate_audio.parse_voice_map_entries(
        ["voice_slot_A=id-a", "Voice-Slot-B=id-b"]
    ) == {"voice_slot_a": "id-a", "voice_slot_b": "id-b"}

    with pytest.raises(ValueError, match="slot=voice_id"):
        generate_audio.parse_voice_map_entries(["missing-equals"])


def test_cli_wrapper_delegates_to_adapter_and_writes_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in (
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_SLOT_A",
        "ELEVENLABS_VOICE_SLOT_B",
        "ELEVENLABS_DEFAULT_VOICE_ID",
    ):
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "ELEVENLABS_API_KEY=cli-test-key",
                "ELEVENLABS_VOICE_SLOT_A=env-voice-a",
                "ELEVENLABS_VOICE_SLOT_B=env-voice-b",
                "ELEVENLABS_PAUSE_SEC=0.3",
            ]
        ),
        encoding="utf-8",
    )
    material_path = tmp_path / "material.json"
    material_path.write_text(
        json.dumps(
            {
                "topic": "Sprint review",
                "target_level": "B2",
                "noticing_focus": "Hedging",
                "turns": [
                    {
                        "order": 1,
                        "speaker": "Maya",
                        "text": "Could we push it back?",
                        "tts_text": "[hesitant] Could we push it back?",
                        "slash_reading": "Could we / push it back?",
                        "cloze_text": "Could we {{c1::push it back}}?",
                        "voice_profile": "voice_slot_A",
                    },
                    {
                        "order": 2,
                        "speaker": "Liam",
                        "text": "Works for me.",
                        "tts_text": "[warmly] Works for me.",
                        "slash_reading": "Works / for me.",
                        "cloze_text": "{{c1::Works}} for me.",
                        "voice_profile": "voice_slot_B",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    output_path = tmp_path / "custom.mp3"
    client = FakeHttpClient()

    exit_code = generate_audio.main(
        [
            str(material_path),
            str(output_path),
            "--env-file",
            str(env_file),
            "--voice-map",
            "voice_slot_A=override-voice-a",
        ],
        http_client=client,
        concat_fn=_fake_concat,
    )

    assert exit_code == 0
    assert output_path.read_bytes() == (
        b"PAUSE=0.3:MP3:[hesitant] Could we push it back?|MP3:[warmly] Works for me."
    )
    assert client.calls[0]["payload"]["model_id"] == "eleven_v4"
    assert "/override-voice-a?" in client.calls[0]["url"]
    assert "/env-voice-b?" in client.calls[1]["url"]

    legacy_client = FakeHttpClient()
    legacy_exit_code = generate_audio.main(
        [
            str(material_path),
            str(tmp_path / "legacy.mp3"),
            "--env-file",
            str(env_file),
            "--model-id",
            "eleven_multilingual_v2",
        ],
        http_client=legacy_client,
        concat_fn=_fake_concat,
    )
    assert legacy_exit_code == 0
    assert [call["payload"]["text"] for call in legacy_client.calls] == [
        "Could we push it back?",
        "Works for me.",
    ]
