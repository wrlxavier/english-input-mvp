# Scope Guardrails

`english-input-mvp` is a local-first, single-user, **stateless** FastAPI tool
that supports active English study by:

1. Generating configurable prompts for external AI chatbots (monologues or
   dialogues, speaker count, turn count, target level, noticing focus, and extra
   instructions).
2. Converting pasted study-material JSON into a downloadable offline `.zip`
   bundle containing synthesized audio (`audio.mp3`) and two print-/tablet-ready
   PDF worksheets (`01_dictation_cloze.pdf` and `02_full_text_slash_reading.pdf`).

This document defines hard boundaries for both human contributors and coding
agents so the app stays small, portable, and focused on material generation.

## Non-Negotiable Boundaries

These four constraints are locked. Do not violate them without an explicit
human decision updating this document first.

### 1. No LLM API integration inside the app

- Study materials are generated outside the app using external chat interfaces
  (e.g., Gemini, Claude, ChatGPT) and the prompt template at
  `prompts/study_material.md`.
- The FastAPI server must **never** install LLM SDKs, call LLM APIs, or require
  LLM API keys.
- The only external API integration allowed is **ElevenLabs TTS** inside the
  audio infrastructure adapter (`app/src/infrastructure/audio/`), which is
  optional: `ELEVENLABS_API_KEY` is never required to boot the server or use
  the Prompt Builder.

### 2. Stateless — no database and no local session storage

- Do **not** introduce PostgreSQL, SQLite, SQLAlchemy, Alembic, Redis, or any
  other database/cache server.
- Do **not** persist sessions, notes, progress logs, or user history to disk
  (`study_data/`, `progress.csv`, `notes.md`, and storage repositories were
  removed in M5).
- Bundle generation operates in memory (using auto-cleaned temporary directories
  only when invoking `ffmpeg` to concatenate turn audio).

### 3. No Anki integration

- Flashcard creation and spaced-repetition management are 100% external.
- Do **not** add Anki entities, prompts, TSV/CSV exporters, review queues, SRS
  scheduling algorithms (SM-2, FSRS), routes, or UI elements.

### 4. No study-execution UI

- Do **not** reintroduce `/study/{session_id}`, an in-browser audio player with
  keyboard shortcuts, 5-step shadowing tabs, interactive cloze diffing,
  closed-book free recall forms, or contextual study guide dialogs.
- Study execution happens offline on printed paper or a tablet using the
  downloaded `.zip` bundle.

## Additional Exclusions

To keep setup fast and complexity low, the app also intentionally excludes:

- **Authentication and multi-user support** — no login flows, JWT, OAuth, RBAC,
  or tenant isolation.
- **Frontend build pipelines** — no Node.js, npm, React, Vue, or bundler step;
  the web UI uses FastAPI + Jinja2 templates with vanilla CSS/JS.
- **Production proxy/infra stack** — no Nginx, Kubernetes, or multi-service
  orchestration.

## Changing Scope

If a future requirement conflicts with any boundary above:

1. Stop before adding dependencies, layers, or infrastructure.
2. Record the trade-off and obtain explicit human approval.
3. Update this file before implementing the change.
