"""Audio synthesis infrastructure adapters."""

from infrastructure.audio.elevenlabs_synthesizer import (
    ELEVENLABS_BASE_URL,
    ElevenLabsAudioSynthesizer,
    HttpPostClient,
    UrllibPostClient,
    concat_mp3_files,
    normalize_slot_key,
    redact_secret,
    resolve_voice_id,
    synthesize_turn,
)

__all__ = [
    "ELEVENLABS_BASE_URL",
    "ElevenLabsAudioSynthesizer",
    "HttpPostClient",
    "UrllibPostClient",
    "concat_mp3_files",
    "normalize_slot_key",
    "redact_secret",
    "resolve_voice_id",
    "synthesize_turn",
]
