"""Audio synthesis infrastructure adapters."""

from infrastructure.audio.elevenlabs_synthesizer import (
    AUDIO_TAG_SUPPORTED_MODELS,
    ELEVENLABS_BASE_URL,
    ElevenLabsAudioSynthesizer,
    HttpPostClient,
    UrllibPostClient,
    concat_mp3_files,
    filter_voice_settings_for_model,
    model_supports_audio_tags,
    normalize_slot_key,
    prepare_text_for_model,
    redact_secret,
    resolve_voice_id,
    synthesize_turn,
)

__all__ = [
    "AUDIO_TAG_SUPPORTED_MODELS",
    "ELEVENLABS_BASE_URL",
    "ElevenLabsAudioSynthesizer",
    "HttpPostClient",
    "UrllibPostClient",
    "concat_mp3_files",
    "filter_voice_settings_for_model",
    "model_supports_audio_tags",
    "normalize_slot_key",
    "prepare_text_for_model",
    "redact_secret",
    "resolve_voice_id",
    "synthesize_turn",
]
