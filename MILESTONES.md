# Milestones

Concrete, checkable exit criteria for delivering `english-input-mvp` `v0.1.0`
without drifting beyond [docs/SCOPE.md](docs/SCOPE.md).

## Status Overview

| Milestone | Title | Status | Focus |
| --- | --- | --- | --- |
| M0 | Foundations | In Progress | Repo skeleton, quality gate, settings, scope guardrails, CI |
| M1 | Domain, application and flat-file storage | Done | Pure domain models, ports/use cases, `study_data/` adapters |
| M2 | Ingestion API and decoupled audio CLI | Done | FastAPI REST routes, exports, data contract, ElevenLabs CLI |
| M3 | Active study web UI | Done | Zero-build Jinja2 UI for 5-step shadowing, cloze, and free recall |
| M4 | Polish, real-use validation and v0.1.0 | In Progress | Prompt templates, architecture docs, 7-day study validation |

## M0 — Foundations

Turn an empty repository into a clean, agent-ready Python project following the
Clean Architecture layout without database, Alembic, Redis, or Nginx overhead.

**Exit criteria:**

- [ ] `make check` (lint, format-check, typecheck, unit tests) passes locally and in CI. *(Passes locally; CI workflow pending M0-05.)*
- [x] Import-boundary test enforces that `domain` and `application` import no FastAPI, Pydantic, Starlette, or HTTP client symbols (`tests/unit/test_import_boundaries.py`).
- [x] `docs/SCOPE.md` and `AGENTS.md` document the three hard constraints: no LLM API inside the app, no built-in SRS/Anki scheduler, flat-file storage only.
- [x] `MILESTONES.md` exists with checkable exit criteria for M0–M4.

## M1 — Domain, application and flat-file storage

Build the core domain models, use cases, and filesystem persistence before
writing any HTTP route or HTML template.

**Exit criteria:**

- [x] Pure Python domain models (`StudySession`, `DialogueTurn`, `AnkiCandidate`, `ProgressEntry`, `RecallNote`) implemented with unit tests on every invariant.
- [x] Application ports and use cases (`ImportSessionUseCase`, `GetSessionUseCase`, `ListSessionsUseCase`, `SaveRecallNoteUseCase`, `LogProgressUseCase`, `ExportDataUseCase`) tested with in-memory fakes.
- [x] Filesystem adapters persist sessions under `study_data/sessions/<session_id>/` and append safely to `study_data/progress.csv`, verified by integration tests using temporary directories.
- [x] Zero database dependencies introduced.

## M2 — Ingestion API and decoupled audio CLI

Expose the FastAPI HTTP surface for managing sessions, uploading optional audio,
logging progress, and exporting data — plus a standalone CLI script under
`scripts/` for optional ElevenLabs synthesis.

**Exit criteria:**

- [x] Endpoints working and covered by integration tests: `GET /health`, `POST /api/v1/sessions`, `GET /api/v1/sessions`, `GET /api/v1/sessions/{id}`, `GET /api/v1/sessions/{id}/audio`, `POST /api/v1/sessions/{id}/recall`, `POST /api/v1/sessions/{id}/log`, and `GET /api/v1/export/progress.csv`, `GET /api/v1/export/sessions/{id}/anki.tsv`, `GET /api/v1/export/sessions/{id}/bundle.zip`.
- [x] `POST /api/v1/sessions` cleanly strips Markdown code fences (```` ```json ````) from pasted chatbot outputs and returns human-readable validation errors.
- [x] `scripts/generate_audio.py` generates per-turn cached MP3s and concatenates them into a single `audio.mp3` (with unit tests using a mocked HTTP client).
- [x] `docs/CONTRACT.md` documents the exact JSON session schema and `progress.csv` columns.

## M3 — Active study web UI

Build the minimal, distraction-free web interface served directly by FastAPI
(Jinja2 + vanilla CSS/JS or HTMX, no Node build step).

**Exit criteria:**

- [x] Session list + "Import New Material" form (paste JSON + optional audio file) works end to end in the browser.
- [x] Listening workspace supports all 5 shadowing stages (diagnostic/dictation cloze, slash reading, mumbling, parallel reading, pure shadowing) with automatic text hide/show rules.
- [x] Audio player supports keyboard shortcuts: play/pause (`Space`), rewind 3s (`ArrowLeft`), forward 3s (`ArrowRight`), and playback speed (`0.75x`–`1.25x`).
- [x] Active Reading workspace displays the `noticing` banner and hides/blurs the original text while writing closed-book `free recall`.
- [x] End-of-session form appends shadowing %, listening gaps, and error notes to `progress.csv`, and export buttons download `progress.csv`, Anki TSV, or session ZIP.

## M4 — Polish, real-use validation and v0.1.0

Close the MVP loop with external LLM prompt templates, concise documentation,
optional single-container local run support, and real daily study validation.

**Exit criteria:**

- [ ] `prompts/weekly_session.md` and `prompts/anki_cards.md` committed and tested against `POST /api/v1/sessions` with real chatbot outputs. *(Templates committed and embedded JSON examples verified via integration test; manual test with an external chatbot still pending.)*
- [x] `README.md` quickstart verified from a clean clone (`make install && make run`).
- [x] `docs/ARCHITECTURE.md` documents the Clean Architecture layers and flat-file storage layout. *(Minimal `Dockerfile` and `compose.yaml` also added as an optional local run path.)*
- [ ] At least 5 real study sessions completed and logged in `progress.csv`, with friction points recorded before tagging `v0.1.0`. *(Manual human validation pending.)*
- [ ] CI green on `main`; `v0.1.0` tagged. *(Pending PR promotion and release tag.)*

## Out-of-Milestone Backlog

See [docs/SCOPE.md](docs/SCOPE.md#deferred-v2-backlog) for v2 items deferred
until after 30 days of real daily use (`BACKLOG-01`, `BACKLOG-02`).
