# english-input-mvp

Local-first FastAPI MVP for active English study (5-step shadowing, dictation
cloze, slash reading, noticing, and closed-book free recall) powered by imported
JSON and optional audio files.

> **Status:** Milestones **M1–M3** are complete and **M4 (Polish, real-use
> validation and v0.1.0)** is in progress. Prompt templates, architecture docs,
> and optional Docker support are in place; real-use study validation, external
> chatbot verification, and tagging `v0.1.0` remain. See
> [MILESTONES.md](MILESTONES.md).

## Non-Negotiable MVP Boundaries

To keep the MVP simple, portable, and lock-in free:

- **No LLM API inside the app** — generate material externally with prompt
  templates in `prompts/` and import the resulting JSON. (Optional audio
  synthesis lives in the standalone CLI script `scripts/generate_audio.py`.)
- **No built-in SRS / Anki scheduler** — export monolingual contextual
  flashcards as Basic HTML `anki.tsv` for direct import into Anki.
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

Start the local FastAPI dev server with:

```bash
make run
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`, the
web UI at `http://127.0.0.1:8000/`, and the health check at
`http://127.0.0.1:8000/health`.

### Optional Docker Setup

A minimal single-service `Dockerfile` and `compose.yaml` are provided as an
optional way to run the app locally without managing a Python environment:

```bash
mkdir -p study_data
docker compose up --build
```

The container mounts `./study_data:/app/study_data`, exposes port `8000`
(override with `PORT=<n>`), and never requires `ELEVENLABS_API_KEY`.

## External LLM Prompt Templates

Generate study material outside the app with the copy-paste templates under
`prompts/`:

- [prompts/weekly_session.md](prompts/weekly_session.md) — accepts recent
  `progress.csv` rows plus a target topic and outputs strict JSON matching
  [docs/CONTRACT.md](docs/CONTRACT.md).
- [prompts/anki_cards.md](prompts/anki_cards.md) — converts target words,
  idioms, or grammatical structures into monolingual contextual Basic HTML
  flashcards (never isolated translations) exportable via
  `POST /api/v1/export/anki.tsv` or automatically from sessions via
  `GET /api/v1/export/sessions/{session_id}/anki.tsv`.

Paste generated JSON directly into `/import` or `POST /api/v1/sessions` (outer
Markdown fences are stripped automatically).

## Standalone ElevenLabs Audio CLI

Audio synthesis is intentionally decoupled from the FastAPI runtime in
[scripts/generate_audio.py](scripts/generate_audio.py) (requires local `ffmpeg`
and `ffprobe` on `PATH` and an optional `ELEVENLABS_API_KEY`).

Configure ElevenLabs once in `.env` (these variables are read only by the CLI
and are never required to boot FastAPI):

```bash
ELEVENLABS_API_KEY=your_api_key
ELEVENLABS_VOICE_SLOT_A=<PRIMARY_OR_FEMALE_VOICE_ID>
ELEVENLABS_VOICE_SLOT_B=<SECONDARY_OR_MALE_VOICE_ID>
ELEVENLABS_DEFAULT_VOICE_ID=<FALLBACK_VOICE_ID>
ELEVENLABS_MODEL_ID=eleven_multilingual_v2
ELEVENLABS_OUTPUT_FORMAT=mp3_44100_128
ELEVENLABS_PAUSE_SEC=0.45
ELEVENLABS_OUTPUT_FILENAME=audio.mp3
ELEVENLABS_WRITE_TIMESTAMPS=false
# Optional voice_settings payload overrides:
ELEVENLABS_STABILITY=0.5
ELEVENLABS_SIMILARITY_BOOST=0.75
ELEVENLABS_STYLE=0.0
ELEVENLABS_SPEED=1.0
```

Then run the script with zero flags (`output_dir` defaults to the parent
directory of `content.json`):

```bash
uv run python scripts/generate_audio.py study_data/sessions/2026-W52-D01/content.json
```

Any CLI flag overrides the matching `.env` value:

```bash
uv run python scripts/generate_audio.py \
  study_data/sessions/2026-W52-D01/content.json \
  study_data/sessions/2026-W52-D01 \
  --voice-map voice_slot_A=<VOICE_ID_A> \
  --voice-map voice_slot_B=<VOICE_ID_B> \
  --model-id eleven_multilingual_v2 \
  --output-format mp3_44100_128 \
  --pause-sec 0.45 \
  --output-filename audio.mp3 \
  --write-timestamps
```

Use `--no-write-timestamps` to override `ELEVENLABS_WRITE_TIMESTAMPS=true` for a
single run.

Each turn is cached locally as `turn_01.mp3`, `turn_02.mp3`, ... alongside
`cache_manifest.json` keyed by content hash (text, voice ID, model, output
format, and optional `voice_settings`), so re-running after editing a single
turn only re-synthesizes that turn before regenerating `audio.mp3`. Pass
`--write-timestamps` (or set `ELEVENLABS_WRITE_TIMESTAMPS=true`) to save the
computed `start_sec` and `end_sec` fields back into the session JSON.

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
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Clean Architecture layers, flat-file storage, and v1 design trade-offs
- [docs/CONTRACT.md](docs/CONTRACT.md) — frozen `content.json`, `progress.csv`, and export schemas
- [MILESTONES.md](MILESTONES.md) — M0–M4 status and exit criteria
- [AGENTS.md](AGENTS.md) — coding-agent instructions and architecture rules
- [CONTRIBUTING.md](CONTRIBUTING.md) — branching model, local checks, and contribution workflow

## License

This project is licensed under the [MIT License](LICENSE).
