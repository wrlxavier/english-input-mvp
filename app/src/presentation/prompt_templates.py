"""Helpers for loading external LLM prompt templates from ``prompts/``."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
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


def suggest_session_id(now: datetime | None = None) -> str:
    """Build a default filesystem-safe session ID suggestion (e.g. 2026-W52-D03)."""
    current = now if now is not None else datetime.now(tz=UTC)
    iso_year, iso_week, iso_weekday = current.isocalendar()
    return f"{iso_year}-W{iso_week:02d}-D{iso_weekday:02d}"
