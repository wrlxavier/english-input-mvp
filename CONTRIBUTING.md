# Contributing

Thank you for contributing to `english-input-mvp`. Always use **English** for
code, docstrings, comments, documentation, tests, and commit messages.

Before proposing new features or dependencies, read:

- [docs/SCOPE.md](docs/SCOPE.md) — non-negotiable MVP boundaries and deferred
  v2 backlog
- [AGENTS.md](AGENTS.md) — Clean Architecture layers, import boundaries, and
  quality rules
- [MILESTONES.md](MILESTONES.md) — active milestone scope and exit criteria

## Branching Model

This repository follows a promotion flow from feature branches to `main`:

```text
feature/* -> dev -> staging -> main
```

| Branch | Purpose | Merged from |
| --- | --- | --- |
| `feature/*` | Short-lived working branches for scoped tasks and issues | Branched from `dev` |
| `dev` | Integration branch for active milestone development | Pull requests from `feature/*` |
| `staging` | Pre-release validation branch for integrated changes | Promotion PR from `dev` |
| `main` | Stable, release-ready branch (tags such as `v0.1.0`) | Promotion PR from `staging` |

### Typical Workflow

1. Create a short-lived branch from `dev`:

   ```bash
   git checkout dev
   git pull origin dev
   git checkout -b feature/<short-description>
   ```

2. Make scoped changes, run the local quality gate (`make check`), and commit
   with a concise, imperative message.
3. Open a pull request targeting `dev`. Ensure all CI checks pass before
   merging.
4. Promote validated changes from `dev` to `staging` via a pull request for
   pre-release verification.
5. Promote `staging` to `main` via a pull request when ready to release.

Do not push directly to `staging` or `main`.

## Local Setup

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

### Install and Configure

```bash
cp .env.example .env
make install
```

All defaults work locally without external services. `ELEVENLABS_API_KEY` is
optional and never required to run the server or tests.

## Quality Gate and CI

Run the full quality gate locally before opening a pull request:

```bash
make check
```

`make check` executes:

1. `make lint` — `uv run ruff check .`
2. `make format-check` — `uv run ruff format --check .`
3. `make typecheck` — `uv run mypy --strict app/src`
4. `make test` — `PYTHONPATH=app/src uv run pytest -m "not integration"`

When modifying filesystem persistence or HTTP routes, also run:

```bash
make test-integration
```

You can optionally run the configured pre-commit hooks on all files with:

```bash
make pre-commit
```

### Continuous Integration

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the
same quality gate (`lint`, `format-check`, `typecheck`, `test`, and
`test-integration`) with `uv` dependency caching on:

- All pull requests
- Pushes to `dev`, `staging`, and `main`
- Manual workflow dispatches

## Pull Request Checklist

- Changes stay within the active milestone and respect the four hard
  constraints in [docs/SCOPE.md](docs/SCOPE.md) (no in-app LLM API, stateless
  execution with no database or local session storage, no Anki integration, and
  no study-execution UI).
- Clean Architecture import boundaries are preserved
  (`tests/unit/test_import_boundaries.py`).
- `.env.example` stays in exact key parity with `Settings` when configuration
  changes.
- No local-only files are committed (`study_data/`, `.env`, audio files such as
  `*.mp3`/`*.wav`/`*.m4a`, or files under `tmp/`).
- `make check` and `make test-integration` pass.
