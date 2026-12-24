"""Integration tests for the stateless exposure history compilation API."""

import pytest
from fastapi.testclient import TestClient

from presentation.main import create_app

pytestmark = pytest.mark.integration


def _sample_record(
    *,
    session_id: str = "sess-1",
    date: str = "2026-12-20",
    status: str = "exposed",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "session_id": session_id,
        "date": date,
        "created_at": f"{date}T10:00:00Z",
        "exposure_status": status,
        "topic": "Sprint planning",
        "target_level": "B2",
        "format": "dialogue",
        "speakers_count": 2,
        "turns_count": 6,
        "noticing_focus": "Hedging",
        "keywords": ["deadline negotiation"],
        "tags": ["workplace"],
        "structures": ["could we + base verb"],
        "vocabulary": ["push back"],
        "pedagogical_notes": "Focused on polite softeners.",
        "metadata_source": "llm",
    }


def test_compile_history_accepts_wrapper_and_array_and_returns_markdown() -> None:
    client = TestClient(create_app())
    records = [
        _sample_record(session_id="s1", date="2026-12-20", status="exposed"),
        _sample_record(session_id="s2", date="2026-12-24", status="generated"),
    ]

    wrapper_resp = client.post("/api/v1/history/compile", json={"records": records})
    array_resp = client.post("/api/v1/history/compile", json=records)

    assert wrapper_resp.status_code == 200
    assert wrapper_resp.headers["content-type"].startswith("text/markdown")
    assert (
        wrapper_resp.headers["content-disposition"]
        == 'attachment; filename="exposure_history.md"'
    )
    assert wrapper_resp.text == array_resp.text
    assert "| deadline negotiation | 2 | 1 | 1 | 2026-12-24 |" in wrapper_resp.text
    assert "does **not** imply" in wrapper_resp.text


def test_compile_history_handles_empty_array_and_errors() -> None:
    client = TestClient(create_app())

    empty_resp = client.post("/api/v1/history/compile", json=[])
    assert empty_resp.status_code == 200
    assert "No exposure records have been saved yet." in empty_resp.text

    blank_resp = client.post(
        "/api/v1/history/compile",
        content=b"   ",
        headers={"Content-Type": "application/json"},
    )
    assert blank_resp.status_code == 400
    assert blank_resp.json()["code"] == "INVALID_JSON"

    malformed_resp = client.post(
        "/api/v1/history/compile",
        content=b"{bad-json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed_resp.status_code == 400
    assert malformed_resp.json()["code"] == "INVALID_JSON"

    wrong_shape_resp = client.post("/api/v1/history/compile", json={"foo": "bar"})
    assert wrong_shape_resp.status_code == 400
    assert wrong_shape_resp.json()["code"] == "INVALID_JSON"

    bad_record = _sample_record()
    bad_record["exposure_status"] = "mastered"
    validation_resp = client.post("/api/v1/history/compile", json=[bad_record])
    assert validation_resp.status_code == 422
    assert validation_resp.json()["code"] == "VALIDATION_ERROR"
