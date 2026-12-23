# Scope Guardrails

`english-input-mvp` is a local-first, single-user FastAPI MVP designed to run an
evidence-based active English study workflow (5-step shadowing, dictation cloze,
slash reading, noticing, and closed-book free recall).

This document defines hard boundaries for both human contributors and coding
agents so the MVP stays small, portable, and focused on daily study execution.

## Non-Negotiable MVP Boundaries

These three constraints are locked for v1. Do not violate them without an
explicit human decision updating this document first.

### 1. No LLM API integration inside the app

- Study materials are generated outside the app using external chat interfaces
  (e.g., Gemini, Claude, ChatGPT) and prompt templates stored under `prompts/`.
- The FastAPI server must **never** install LLM SDKs, call LLM APIs, or require
  LLM API keys.
- Users paste generated JSON (and optionally upload audio) into the app.
- The standalone CLI script `scripts/generate_audio.py` (planned in M2) is the
  only component allowed to call an external synthesis API (ElevenLabs TTS), and
  it must remain decoupled from the FastAPI runtime. `ELEVENLABS_API_KEY` is
  optional and never required to start or use the server.

### 2. No built-in SRS / Anki scheduler

- Do **not** implement spaced-repetition scheduling algorithms (e.g., SM-2,
  FSRS), review queues, due-date tracking, card grading states, or deck
  databases.
- Instead, the app exports tab-separated cloze cards (`anki.tsv`) ready for
  direct import into Anki.

### 3. Flat-file storage (`study_data/`) only

- All persistent data lives as open, human-readable files under `STUDY_DATA_DIR`
  (default: `./study_data/`):
  - `study_data/sessions/<session_id>/content.json`
  - `study_data/sessions/<session_id>/notes.md`
  - `study_data/sessions/<session_id>/audio.<ext>` (optional)
  - `study_data/progress.csv`
- Do **not** introduce PostgreSQL, SQLite, SQLAlchemy, Alembic, Redis, or any
  other database/cache server.
- Repository ports in `app/src/application/` keep the design extensible if
  another storage backend is ever warranted after real-world use.

## Additional v1 Exclusions

To keep setup fast and complexity low, v1 also intentionally excludes:

- **Authentication and multi-user support** — no login flows, JWT, OAuth, RBAC,
  or tenant isolation.
- **Frontend build pipelines** — no Node.js, npm, React, Vue, or bundler step;
  the web UI uses FastAPI + Jinja2 templates with vanilla CSS/JS or HTMX.
- **Production proxy/infra stack** — no Nginx, Kubernetes, or multi-service
  orchestration.

## Deferred v2 Backlog

These ideas are intentionally deferred until after at least 30 days of real
daily study with v1:

- **[BACKLOG-01]** Browser microphone self-recording for Shadowing Ladder
  comparison against reference audio.
- **[BACKLOG-02]** Turn-level audio timestamp jumping in the UI using optional
  `start_sec` / `end_sec` metadata emitted by `scripts/generate_audio.py`.

## Changing Scope

If a future requirement conflicts with any boundary above:

1. Stop before adding dependencies, layers, or infrastructure.
2. Record the trade-off and obtain explicit human approval.
3. Update this file before implementing the change.
