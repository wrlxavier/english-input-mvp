"""Helpers for loading and building external LLM prompts from ``prompts/``."""

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"
STUDY_MATERIAL_TEMPLATE_NAME = "study_material.md"
MAX_SPEAKERS_COUNT = 4

VOICE_SLOT_DESCRIPTIONS: tuple[str, ...] = (
    "voice_slot_A (male, young adult, aged 20-30)",
    "voice_slot_B (female, young adult, aged 20-30)",
    "voice_slot_C (male, mature adult, 40s-50s+)",
    "voice_slot_D (female, mature adult, 40s-50s+)",
)

EXPRESSIVE_AUDIO_ENABLED_INSTRUCTION = """Enabled — populate `tts_text` for every turn with ElevenLabs inline Audio Tags:
  - Keep `text`, `slash_reading`, `cloze_text`, `topic`, `noticing_focus`, `speaker`, `tone_emotion`, and `pace` completely FREE of `[...]` Audio Tags and SSML markup.
  - Set `tts_text` to the EXACT same spoken words as `text`, adding natural inline square-bracket cues (`[...]`) immediately before the words they affect.
  - Categories: emotions (`[excited]`, `[anxious]`, `[tired]`, `[curious]`, `[mad]`, `[thoughtful]`, `[skeptical]`), delivery/volume (`[whispers]`, `[shouts]`, `[softly]`, `[quietly]`), pacing (`[slowly]`, `[rushed]`, `[drawn out]`; use `[pause]` sparingly and prefer `...` or `—`), human reactions (`[laughs]`, `[sighs]`, `[gasps]`, `[clears throat]`, `[stammers]`), and layered free-form cues (`[whispering, tense]`, `[starting calm, then losing patience]`).
  - Tone persists across following words in the same turn until overridden by a new tag.
  - NEVER put spoken words inside brackets: write `[whispers] Come closer.` (NOT `[whispers come closer]`, which skips speaking those words).
  - NEVER use SSML tags (such as `<break time="1s"/>`); use punctuation (`...`, `—`, `ALL CAPS` for stress) alongside Audio Tags.
  - Exercise restraint: use tags purposefully and sparingly (typically 1–2 natural cues per turn where contextually fitting, not on every phrase)."""  # noqa: E501

EXPRESSIVE_AUDIO_DISABLED_INSTRUCTION = (
    "Disabled — omit `tts_text` (or set it to `null`). Do NOT include any "
    "square-bracket `[...]` Audio Tags or SSML tags anywhere in the JSON; "
    "rely only on natural punctuation (`...`, `—`, commas) for phrasing."
)

EXPOSURE_HISTORY_GUIDANCE_BLOCK = """### Learner Exposure History (i + 1 Principle)
The user is attaching a compiled Markdown file (`exposure_history.md`) summarizing the learner's English exposure history.
- Treat this file strictly as an **exposure** record (materials previously generated and/or presented) — do **not** assume all listed structures or vocabulary have been mastered.
- Apply the comprehensible input (`i + 1`) principle: use familiar contexts, grammatical structures, and vocabulary from the history as a reliable foundation, while avoiding literal repetition of identical scenarios, phrasings, or approaches.
- Introduce a small, controlled increase in difficulty (for example, pairing known structures with slightly richer collocations, a new discourse connector, a subtle register shift, or a natural grammatical extension)."""  # noqa: E501

_TEXT_FENCE_RE = re.compile(r"```text\s*(.*?)\s*```", re.DOTALL)


def extract_prompt_text_block(markdown_path: Path) -> str:
    """Extract the first fenced ``text`` prompt block from a Markdown template.

    Args:
        markdown_path: Path to a prompt template Markdown file.

    Returns:
        The stripped prompt template text inside the ``text`` code fence.

    Raises:
        FileNotFoundError: If ``markdown_path`` does not exist.
        ValueError: If no fenced ``text`` block is found in the file.
    """
    content = markdown_path.read_text(encoding="utf-8")
    match = _TEXT_FENCE_RE.search(content)
    if match is None:
        raise ValueError(f"No fenced ```text``` block found in {markdown_path}.")
    return match.group(1).strip()


def load_study_material_template(prompts_dir: Path | None = None) -> str:
    """Load the study material prompt template text from disk.

    Args:
        prompts_dir: Optional directory override for unit testing.

    Returns:
        The raw prompt template string containing ``{{PLACEHOLDER}}`` tokens.
    """
    base_dir = prompts_dir if prompts_dir is not None else PROMPTS_DIR
    return extract_prompt_text_block(base_dir / STUDY_MATERIAL_TEMPLATE_NAME)


def format_speaker_slots(speakers_count: int) -> str:
    """Build voice-casting guidance covering the four fixed voice profiles."""
    if (
        isinstance(speakers_count, bool)
        or speakers_count < 1
        or speakers_count > MAX_SPEAKERS_COUNT
    ):
        raise ValueError(
            f"speakers_count must be an integer between 1 and {MAX_SPEAKERS_COUNT}."
        )

    catalog = "; ".join(VOICE_SLOT_DESCRIPTIONS)
    if speakers_count == 1:
        return (
            "1 speaker (monologue) - choose the single best-fitting voice slot "
            f"from: {catalog}."
        )
    return (
        f"{speakers_count} speakers - choose exactly {speakers_count} distinct "
        f"voice slots matching each character's gender and age from: {catalog}."
    )


def format_audio_direction(*, expressive_audio: bool = True) -> str:
    """Return ElevenLabs Audio Tags guidance for the external LLM prompt."""
    return (
        EXPRESSIVE_AUDIO_ENABLED_INSTRUCTION
        if expressive_audio
        else EXPRESSIVE_AUDIO_DISABLED_INSTRUCTION
    )


def format_history_guidance(*, use_exposure_history: bool = False) -> str:
    """Return optional *i + 1* exposure-history prompt guidance (empty if off)."""
    if not use_exposure_history:
        return ""
    return f"{EXPOSURE_HISTORY_GUIDANCE_BLOCK}\n\n"


def build_study_material_prompt(
    *,
    topic: str,
    target_level: str = "B2",
    speakers_count: int = 2,
    turns_count: int = 8,
    noticing_focus: str | None = None,
    expressive_audio: bool = True,
    use_exposure_history: bool = False,
    extra_instructions: str | None = None,
    prompts_dir: Path | None = None,
) -> str:
    """Build a complete external-chatbot prompt from the shared template.

    Args:
        topic: Real-world scenario or topic for the material.
        target_level: Learner CEFR level (e.g., ``B1``, ``B2``, ``C1``).
        speakers_count: Number of distinct speakers (``1`` to ``4``).
        turns_count: Desired number of spoken turns.
        noticing_focus: Optional grammar, discourse, or connected-speech focus.
        expressive_audio: Whether to instruct the LLM to include ElevenLabs
            inline Audio Tags in ``tts_text``.
        use_exposure_history: Whether to include the *i + 1* instruction block
            telling the LLM that an exposure-history Markdown file is attached.
        extra_instructions: Optional free-text instructions.
        prompts_dir: Optional directory override for unit testing.

    Returns:
        Interpolated prompt string ready to copy into an external chatbot.
    """
    cleaned_topic = topic.strip()
    cleaned_level = target_level.strip()
    if not cleaned_topic:
        raise ValueError("topic must not be empty.")
    if not cleaned_level:
        raise ValueError("target_level must not be empty.")
    if (
        isinstance(speakers_count, bool)
        or speakers_count < 1
        or speakers_count > MAX_SPEAKERS_COUNT
    ):
        raise ValueError(
            f"speakers_count must be an integer between 1 and {MAX_SPEAKERS_COUNT}."
        )
    if isinstance(turns_count, bool) or turns_count < 1:
        raise ValueError("turns_count must be a positive integer.")

    focus = (
        noticing_focus.strip()
        if noticing_focus and noticing_focus.strip()
        else "Choose a high-value feature for this topic and level."
    )
    extra = (
        extra_instructions.strip()
        if extra_instructions and extra_instructions.strip()
        else "None."
    )
    template = load_study_material_template(prompts_dir)
    return (
        template.replace("{{TARGET_TOPIC}}", cleaned_topic)
        .replace("{{TARGET_LEVEL}}", cleaned_level)
        .replace("{{SPEAKER_COUNT}}", str(speakers_count))
        .replace("{{TURN_COUNT}}", str(turns_count))
        .replace("{{NOTICING_FOCUS}}", focus)
        .replace("{{SPEAKER_SLOTS}}", format_speaker_slots(speakers_count))
        .replace(
            "{{AUDIO_DIRECTION}}",
            format_audio_direction(expressive_audio=expressive_audio),
        )
        .replace(
            "{{HISTORY_GUIDANCE}}",
            format_history_guidance(use_exposure_history=use_exposure_history),
        )
        .replace("{{EXTRA_INSTRUCTIONS}}", extra)
    )
