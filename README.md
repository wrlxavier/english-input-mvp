# english-input-mvp

Local-first FastAPI MVP for active English study (5-step shadowing, dictation
cloze, slash reading, noticing, and closed-book free recall) powered by imported
JSON and optional audio files.

> **Status:** Milestone **M0 (Foundations)** is in progress. The Clean
> Architecture skeleton, quality toolchain, settings, logging, and scope
> guardrails are in place; domain models, storage adapters, HTTP endpoints, and
> web UI are scheduled across M1–M4. See [MILESTONES.md](MILESTONES.md).

## Non-Negotiable MVP Boundaries

To keep the MVP simple, portable, and lock-in free:

- **No LLM API inside the app** — generate material externally with prompt
  templates and import the resulting JSON. (Optional audio synthesis lives in a
  standalone CLI script planned for M2.)
- **No built-in SRS / Anki scheduler** — export cloze cards as `anki.tsv` for
  direct import into Anki.
- **Flat-file storage (`study_data/`) only** — sessions, notes, optional audio,
  and `progress.csv` live as plain files with zero database dependencies.

Full details and deferred v2 ideas live in [docs/SCOPE.md](docs/SCOPE.md).

## Clean Architecture Overview

Source code under `app/src/` follows four inward-pointing layers:

| Layer | Responsibility | Depends on |
| --- | --- | --- |
| `domain` | Pure entities, value objects, invariants, domain errors | Python standard library only |
| `application` | Use cases, ports/interfaces, workflow orchestration | `domain` |
| `infrastructure` | Settings, logging, flat-file storage and export adapters | `application`, `domain` |
| `presentation` | FastAPI app, routers, schemas, Jinja2 templates, static assets | `application`, `infrastructure`, `domain` |

```text
presentation -> application -> domain
infrastructure -> application -> domain
```

Automated import-boundary checks in
[tests/unit/test_import_boundaries.py](tests/unit/test_import_boundaries.py)
ensure `domain` and `application` stay free of FastAPI, Starlette, Pydantic, and
HTTP client imports.

## Quickstart

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

### 1. Configure environment variables

```bash
cp .env.example .env
```

All defaults work locally out of the box (`STUDY_DATA_DIR=./study_data`,
`LOG_LEVEL=INFO`). `ELEVENLABS_API_KEY` is optional and never required to run
the server.

### 2. Install dependencies

```bash
make install
```

### 3. Run the quality gate

```bash
make check
```

Once the FastAPI entrypoint (`presentation.main:app`) is wired in M2, start the
local dev server with:

```bash
make run
```

## Development Commands

| Command | Description |
| --- | --- |
| `make help` | List available targets |
| `make install` | Sync dependencies (`uv sync`) |
| `make run` | Run local FastAPI dev server (`uvicorn`) |
| `make lint` | Run Ruff linter |
| `make format` | Format code with Ruff |
| `make format-check` | Check Ruff formatting |
| `make typecheck` | Run `mypy --strict app/src` |
| `make test` | Run unit tests (`pytest -m "not integration"`) |
| `make test-integration` | Run integration tests (`pytest -m integration`) |
| `make pre-commit` | Run pre-commit hooks on all files |
| `make check` | Run `lint`, `format-check`, `typecheck`, and `test` |

## Project Layout

```text
.
├── app/src/
│   ├── domain/              # Pure entities, value objects, invariants
│   ├── application/         # Use cases and ports
│   ├── infrastructure/      # Config, logging, flat-file storage adapters
│   └── presentation/        # FastAPI routers, schemas, templates, static
├── docs/                    # Scope guardrails and project documentation
├── prompts/                 # External LLM prompt templates
├── scripts/                 # Standalone CLI helpers
└── tests/
    ├── unit/                # Fast isolated tests and import-boundary checks
    └── integration/         # Filesystem and HTTP integration tests
```

## Documentation

- [docs/SCOPE.md](docs/SCOPE.md) — non-negotiable MVP boundaries and v2 backlog
- [MILESTONES.md](MILESTONES.md) — M0–M4 status and exit criteria
- [AGENTS.md](AGENTS.md) — coding-agent instructions and architecture rules
- [CONTRIBUTING.md](CONTRIBUTING.md) — branching model, local checks, and contribution workflow

## License

This project is licensed under the [MIT License](LICENSE).
