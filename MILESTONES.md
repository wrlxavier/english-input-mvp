# Milestones

Concrete, checkable exit criteria for `english-input-mvp`, including the **M5**
pivot to a stateless material generator (`v0.2.0`) aligned with
[docs/SCOPE.md](docs/SCOPE.md).

## Status Overview

| Milestone | Title | Status | Focus |
| --- | --- | --- | --- |
| M0 | Foundations | Done | Repo skeleton, quality gate, settings, scope guardrails, CI |
| M1 | Domain, application and flat-file storage | Superseded by M5 | Original `study_data/` architecture (replaced in M5) |
| M2 | Ingestion API and decoupled audio CLI | Superseded by M5 | Session CRUD, exports, standalone audio CLI (replaced in M5) |
| M3 | Active study web UI | Superseded by M5 | In-browser shadowing/recall workspace (replaced in M5) |
| M4 | Polish, real-use validation and v0.1.0 | Superseded by M5 | Original v0.1.0 prompts/docs (pivoted before tagging) |
| M5 | Pivot to Stateless Material Generator (Prompt Builder + Audio & PDF ZIP) | In Progress | Stateless prompt builder + JSON-to-ZIP (`audio.mp3` + 2 PDFs) |

## M0 — Foundations

Turn an empty repository into a clean, agent-ready Python project following the
Clean Architecture layout without database, Alembic, Redis, or Nginx overhead.

**Exit criteria:**

- [x] `make check` (lint, format-check, typecheck, unit tests) passes locally and in CI.
- [x] Import-boundary test enforces that `domain` and `application` import no FastAPI, Pydantic, Starlette, or HTTP client symbols (`tests/unit/test_import_boundaries.py`).
- [x] `docs/SCOPE.md` and `AGENTS.md` document the hard architectural constraints.
- [x] `MILESTONES.md` exists with checkable exit criteria.

## M1–M4 — Original Study-Execution MVP (Superseded by M5)

Milestones M1–M4 delivered a local-first active-study web app with
`study_data/` flat-file storage, Anki TSV export, and a 5-step shadowing UI.
After initial use, the project pivoted in M5 to a simpler, stateless workflow:
configure a prompt, generate JSON externally, download `audio.mp3` plus two
print-/tablet-friendly PDF worksheets in a `.zip`, and study offline.

## M5 — Pivot to Stateless Material Generator (Prompt Builder + Audio & PDF ZIP)

Refactor `english-input-mvp` into a stateless support tool focused exclusively on
prompt generation and packaging synthesized audio + PDF worksheets into a `.zip`.

**Exit criteria:**

- [x] No session data, progress logs, or notes are persisted to disk (`study_data/` and storage repositories removed).
- [x] All Anki-related code, prompts, tests, and documentation are completely removed.
- [x] Web UI is streamlined into a direct, frictionless workflow: **Configure & copy Prompt** -> **Paste AI JSON** -> **Download `.zip`**.
- [x] The generated `.zip` bundle contains `audio.mp3`, `01_dictation_cloze.pdf`, `02_full_text_slash_reading.pdf`, and preserved intermediate assets under `artifacts/` (`prompt_options.json`, `prompt.txt`, `material.json`, and `audio_parts/turn_XX.mp3`).
- [ ] `make check` (Ruff, mypy strict, unit tests + import-boundary tests) and `make test-integration` pass locally and in CI. *(Passing locally; CI confirmation pending push/PR.)*
- [x] Documentation (`README.md`, `docs/SCOPE.md`, `docs/CONTRACT.md`, `docs/ARCHITECTURE.md`, `AGENTS.md`, `MILESTONES.md`) is updated to reflect the new stateless architecture.
- [ ] Manual end-to-end validation with an external chatbot and live ElevenLabs audio synthesis completed before tagging `v0.2.0`. *(Manual human validation and release tag pending.)*

### M5 Issues

- [x] `[M5-01]` Update scope guardrails, JSON contract, and remove Anki artifacts
- [x] `[M5-02]` Simplify Domain and Application layers for stateless architecture
- [x] `[M5-03]` Migrate ElevenLabs audio synthesis into an infrastructure adapter
- [x] `[M5-04]` Implement PDF renderers (Cloze & Slash Reading) and in-memory ZIP packager
- [x] `[M5-05]` Refactor FastAPI routes for stateless material generation and ZIP download
- [x] `[M5-06]` Rebuild Web UI: Configurable Prompt Builder + ZIP Material Generator
- [x] `[M5-07]` Final cleanup, Docker/README/Architecture updates, and `v0.2.0` release preparation *(code & docs complete; manual E2E check, CI run, and git tag pending)*
