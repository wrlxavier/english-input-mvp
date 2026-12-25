# Agent Instructions

Guidance for coding agents working in `english-input-mvp`.

## Project Overview

`english-input-mvp` is a local-first, single-user, **stateless** FastAPI tool
for generating offline English study materials:

1. Configurable external-LLM prompt builder (`prompts/study_material.md`).
2. Direct JSON-to-ZIP generator producing `audio.mp3` (via ElevenLabs),
   `01_dictation_cloze.pdf`, `02_full_text_slash_reading.pdf`, and preserved
   intermediate assets under `artifacts/` (`prompt_options.json`, `prompt.txt`,
   `material.json`, `audio_parts/turn_XX.mp3`) entirely in memory (with
   auto-cleaned temp directories only for `ffmpeg` concatenation).

Always use **English** for code, docstrings, comments, documentation, tests,
and commit messages.

## Scope Guardrails (Hard Constraints)

Read [docs/SCOPE.md](docs/SCOPE.md) before proposing dependencies or new
infrastructure. The four non-negotiable boundaries are:

1. **No LLM API integration inside the app.** Do not add LLM SDKs, API calls,
   or LLM API keys to `app/`. Content is generated externally via
   `prompts/study_material.md`. The only allowed external API integration is
   ElevenLabs TTS inside `app/src/infrastructure/audio/`.
2. **Stateless — no database and no local session storage.** Do not add
   PostgreSQL, SQLite, SQLAlchemy, Alembic, Redis, `study_data/`, session
   repositories, `progress.csv`, or `notes.md`.
3. **No Anki integration.** Do not add Anki entities, prompts, TSV exporters,
   spaced-repetition schedulers, review queues, routes, or UI elements.
4. **No study-execution UI.** Do not reintroduce `/study/{session_id}`, audio
   players, shadowing tabs, interactive cloze diffing, free recall forms, or
   study guide dialogs.

Also do **not** introduce authentication/multi-user flows, Node.js/npm build
steps, or Nginx/reverse-proxy stacks. Keep changes strictly scoped to the active
milestone in [MILESTONES.md](MILESTONES.md).

## Clean Architecture Boundaries

Source code lives under `app/src/` with four strict layers:

| Layer | Path | Responsibility | Allowed imports |
| --- | --- | --- | --- |
| `domain` | `app/src/domain/` | Pure entities (`StudyMaterial`, `DialogueTurn`), invariants, domain errors | Python standard library only |
| `application` | `app/src/application/` | Use cases (`GenerateStudyBundleUseCase`), ports (`AudioSynthesizer`, `PdfRenderer`, `BundlePackager`), application errors | Python standard library and `domain` |
| `infrastructure` | `app/src/infrastructure/` | Settings, structured logging, ElevenLabs audio adapter, PDF renderer, in-memory ZIP packager | `application`, `domain`, stdlib, configured libraries |
| `presentation` | `app/src/presentation/` | FastAPI app, routers (`routers/v1/materials.py`, `health.py`, `web.py`), Pydantic schemas, Jinja2 templates, static assets | `application`, `infrastructure`, `domain`, FastAPI/Pydantic/Jinja2 |

Dependency direction always points inward:

```text
presentation -> application -> domain
infrastructure -> application -> domain
```

Automated enforcement lives in
[tests/unit/test_import_boundaries.py](tests/unit/test_import_boundaries.py).
`domain` and `application` must never import `fastapi`, `starlette`, `pydantic`,
`pydantic_settings`, `uvicorn`, `jinja2`, `httpx`, `requests`, `urllib3`,
`aiohttp`, `http.client`, or `urllib.request`, nor any outer layer.

## Repository Layout

```text
.
├── app/src/
│   ├── domain/              # Pure business rules (no frameworks)
│   ├── application/         # Use cases, errors, and ports (no frameworks)
│   ├── infrastructure/      # Config, logging, audio, pdf, packaging adapters
│   └── presentation/        # FastAPI routers, schemas, templates, static
├── docs/                    # Scope guardrails, contract, architecture
├── prompts/                 # External LLM prompt template (study_material.md)
├── scripts/                 # Optional thin CLI wrappers (generate_audio.py)
└── tests/
    ├── unit/                # Fast isolated tests + import-boundary checks
    └── integration/         # HTTP route and prompt-template tests (marker: integration)
```

Do not commit local-only files such as `study_data/`, `.env`, audio files
(`*.mp3`, `*.wav`, `*.m4a`), or unversioned scratch files under `tmp/`.

## Configuration & Secrets

- Runtime configuration is centralized in
  [app/src/infrastructure/config/settings.py](app/src/infrastructure/config/settings.py).
- Keep [.env.example](.env.example) in exact key parity with `Settings`.
- `ELEVENLABS_API_KEY` is optional to boot FastAPI (so the Prompt Builder works
  without it), required only when synthesizing audio, and must never be logged
  (use `Settings.secret_values()` with the logging redaction filter).

## Code Quality & Required Checks

- **Runtime & tooling:** Python 3.12+, managed with `uv`.
- **Lint & format:** Ruff (`line-length = 88`, Google-style docstrings via `D`
  rules). Tests ignore `D` rules; `__init__.py` ignores `D104`.
- **Type checking:** `mypy --strict app/src` with `pydantic.mypy`.
- **Tests:** `pytest` with `--strict-markers` (`unit` and `integration`).

Run the full quality gate before finishing any code or doc change:

```bash
make check
```

`make check` runs `lint`, `format-check`, `typecheck`, and `test` (non-integration
unit tests). When modifying adapters or HTTP routes, also run:

```bash
make test-integration
```

## Key References

- [docs/SCOPE.md](docs/SCOPE.md) — non-negotiable stateless boundaries
- [docs/CONTRACT.md](docs/CONTRACT.md) — input JSON and output `.zip` contract
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Clean Architecture layers and bundle flow
- [MILESTONES.md](MILESTONES.md) — M0–M5 status and exit criteria
- [README.md](README.md) — quickstart, commands, and voice configuration
- [Makefile](Makefile) — canonical local development and check commands
