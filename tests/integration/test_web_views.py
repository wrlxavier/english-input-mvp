"""Integration tests for the stateless Prompt Builder & ZIP Generator web UI."""

import re

import pytest
from fastapi.testclient import TestClient

from infrastructure.config.settings import Settings
from presentation.dependencies import get_app_settings
from presentation.main import create_app

pytestmark = pytest.mark.integration


def _make_client(*, api_key: str | None = None) -> TestClient:
    app = create_app()
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        ELEVENLABS_API_KEY=api_key,
    )
    app.dependency_overrides[get_app_settings] = lambda: settings
    return TestClient(app)


def test_home_page_renders_prompt_builder_and_zip_generator() -> None:
    client = _make_client(api_key=None)
    response = client.get("/")

    assert response.status_code == 200
    body = response.text
    assert "Build Prompt" in body
    assert "Generate ZIP Bundle" in body
    assert "pb-speakers-count" in body
    assert "pb-turns-count" in body
    assert "pb-noticing-focus" in body
    assert "pb-expressive-audio" in body
    assert "Expressive ElevenLabs Audio Tags" in body
    assert "pb-use-exposure-history" in body
    assert "Use exposure history (i + 1)" in body
    history_checkbox_match = re.search(
        r'<input[^>]*id="pb-use-exposure-history"[^>]*>',
        body,
    )
    assert history_checkbox_match is not None
    assert "checked" not in history_checkbox_match.group(0)
    assert "Exposure History" in body
    assert "panel-history" in body
    assert "history-export-md-btn" in body
    assert "history-import-btn" in body
    assert "Exposure record, not mastery." in body
    assert "pb-extra-instructions" in body
    assert "Copy Prompt" in body
    assert "Generate &amp; Download Bundle (.zip)" in body
    assert "01_dictation_cloze.pdf" in body
    assert "02_full_text_slash_reading.pdf" in body
    assert "artifacts/" in body
    assert "4 presets" in body
    assert "Prompt Builder only" in body
    assert "ELEVENLABS_API_KEY is not configured" in body
    assert "Anki" not in body
    assert "progress.csv" not in body


def test_home_page_shows_audio_ready_without_leaking_secret() -> None:
    secret = "sk_live_never_render_this_secret_in_html"
    client = _make_client(api_key=secret)
    response = client.get("/")

    assert response.status_code == 200
    assert "Audio ready" in response.text
    assert "ELEVENLABS_API_KEY is not configured" not in response.text
    assert secret not in response.text


@pytest.mark.parametrize(
    "legacy_path",
    ["/study/2026-W52-D01", "/import", "/prompts"],
)
def test_removed_legacy_web_routes_return_404(legacy_path: str) -> None:
    client = _make_client()
    response = client.get(legacy_path)
    assert response.status_code == 404
