# Agent Instructions

Guidance for coding agents working in `english-input-mvp`.

## Project Overview

`english-input-mvp` is a local-first, single-user FastAPI MVP for active
English study (5-step shadowing, dictation cloze, slash reading, noticing, and
closed-book free recall) powered by imported JSON and optional audio files.

Always use **English** for code, docstrings, comments, documentation, tests,
and commit messages.

## Scope Guardrails (Hard Constraints)

Read [docs/SCOPE.md](docs/SCOPE.md) before proposing dependencies or new
infrastructure. The three non-negotiable MVP boundaries are:

1. **No LLM API integration inside the app.** Do not add LLM SDKs, API calls,
   or LLM API keys to `app/`. Content is generated externally via templates in
   `prompts/`. The only external synthesis integration allowed is the
   standalone, optional CLI script `scripts/generate_audio.py` (ElevenLabs).
2. **No built-in SRS / Anki scheduler.** Do not build spaced-repetition engines,
   review queues, or card-scheduling state. Export tab-separated cloze cards
   (`anki.tsv`) for Anki instead.
3. **Flat-file storage (`study_data/`) only.** Do not add PostgreSQL, SQLite,
   SQLAlchemy, Alembic, Redis, or any other database/cache. All state lives as
   plain files (`content.json`, `notes.md`, `audio.<ext>`, `progress.csv`)
   under `STUDY_DATA_DIR`.

Also do **not** introduce authentication/multi-user flows, Node.js/npm build
steps, or Nginx/reverse-proxy stacks. Keep changes strictly scoped to the active
milestone in [MILESTONES.md](MILESTONES.md).

## Clean Architecture Boundaries

Source code lives under `app/src/` with four strict layers:

| Layer | Path | Responsibility | Allowed imports |
| --- | --- | --- | --- |
| `domain` | `app/src/domain/` | Pure entities, value objects, invariants, domain errors | Python standard library only |
| `application` | `app/src/application/` | Use cases, ports/interfaces, workflow orchestration | Python standard library and `domain` |
| `infrastructure` | `app/src/infrastructure/` | Settings, structured logging, flat-file storage/export adapters | `application`, `domain`, stdlib, configured libraries |
| `presentation` | `app/src/presentation/` | FastAPI app, routers (`routers/v1/`), Pydantic schemas, Jinja2 templates, static assets | `application`, `infrastructure`, `domain`, FastAPI/Pydantic/Jinja2 |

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
│   ├── application/         # Use cases and ports (no frameworks)
│   ├── infrastructure/      # Config, logging, flat-file adapters
│   └── presentation/        # FastAPI routers, schemas, templates, static
├── docs/                    # Scope guardrails (and planned CONTRACT/ARCHITECTURE)
├── prompts/                 # External LLM prompt templates (planned in M4)
├── scripts/                 # Standalone CLI helpers (e.g., generate_audio.py)
└── tests/
    ├── unit/                # Fast isolated tests + import-boundary checks
    └── integration/         # Filesystem and HTTP route tests (marker: integration)
```

Do not commit local-only files such as `study_data/`, `.env`, audio files
(`*.mp3`, `*.wav`, `*.m4a`), or unversioned scratch files under `tmp/`.

## Configuration & Secrets

- Runtime configuration is centralized in
  [app/src/infrastructure/config/settings.py](app/src/infrastructure/config/settings.py).
- Keep [.env.example](.env.example) in exact key parity with `Settings`.
- `ELEVENLABS_API_KEY` is optional and used only by the standalone audio CLI.
  It must never be required to boot the FastAPI server and must never be logged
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
unit tests). When modifying filesystem persistence or HTTP routes, also run:

```bash
make test-integration
```

## Key References

- [docs/SCOPE.md](docs/SCOPE.md) — non-negotiable MVP boundaries and v2 backlog
- [MILESTONES.md](MILESTONES.md) — M0–M4 status and exit criteria
- [README.md](README.md) — quickstart, commands, and project overview
- [Makefile](Makefile) — canonical local development and check commands
