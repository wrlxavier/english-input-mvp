"""Helpers for loading and building external LLM prompts from ``prompts/``."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"

_TEXT_FENCE_RE = re.compile(r"```text\s*(.*?)\s*```", re.DOTALL)


@dataclass(frozen=True, slots=True)
class PromptTemplates:
    """Extracted raw prompt text blocks from repository Markdown templates."""

    weekly_session: str
    anki_cards: str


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


def load_prompt_templates(prompts_dir: Path | None = None) -> PromptTemplates:
    """Load the weekly session and Anki card prompt templates from disk.

    Args:
        prompts_dir: Optional directory override for unit testing.

    Returns:
        Loaded :class:`PromptTemplates` containing raw template text.
    """
    base_dir = prompts_dir if prompts_dir is not None else PROMPTS_DIR
    return PromptTemplates(
        weekly_session=extract_prompt_text_block(base_dir / "weekly_session.md"),
        anki_cards=extract_prompt_text_block(base_dir / "anki_cards.md"),
    )


def _format_target_chunks(target_chunks: Sequence[str] | str) -> str:
    """Normalize target chunks into a bulleted list suitable for prompting."""
    if isinstance(target_chunks, str):
        normalized = target_chunks.strip()
        if not normalized:
            raise ValueError("target_chunks must not be empty.")
        return normalized

    cleaned = [chunk.strip() for chunk in target_chunks if chunk.strip()]
    if not cleaned:
        raise ValueError("target_chunks must contain at least one non-empty item.")
    return "\n".join(f"- {chunk}" for chunk in cleaned)


def build_anki_cards_prompt(
    *,
    target_level: str,
    context_topic: str,
    target_chunks: Sequence[str] | str,
    prompts_dir: Path | None = None,
) -> str:
    """Build a standalone monolingual Anki card prompt from the shared template.

    Args:
        target_level: Learner CEFR level (e.g., ``B2``).
        context_topic: Domain or conversation context for example sentences.
        target_chunks: Raw chunk list text or sequence of target expressions.
        prompts_dir: Optional directory override for unit testing.

    Returns:
        The interpolated prompt string ready for an external LLM.
    """
    level = target_level.strip()
    topic = context_topic.strip()
    if not level:
        raise ValueError("target_level must not be empty.")
    if not topic:
        raise ValueError("context_topic must not be empty.")

    formatted_chunks = _format_target_chunks(target_chunks)
    template = load_prompt_templates(prompts_dir).anki_cards
    return (
        template.replace("{{TARGET_LEVEL}}", level)
        .replace("{{CONTEXT_TOPIC}}", topic)
        .replace("{{TARGET_CHUNKS}}", formatted_chunks)
    )
