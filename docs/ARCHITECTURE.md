# Architecture

`english-input-mvp` is a local-first, single-user FastAPI application built
around **Clean Architecture** and **plain flat-file storage**. This document
summarizes the layer boundaries, dependency rules, persistence layout, and the
deliberate scope decisions behind v1.

## Clean Architecture Layers

All runtime source code lives under `app/src/` and is organized into four
layers:

| Layer | Path | Responsibility | Allowed imports |
| --- | --- | --- | --- |
| `domain` | `app/src/domain/` | Pure entities (`StudySession`, `DialogueTurn`, `AnkiCandidate`, `RecallNote`, `ProgressEntry`), value objects (`SessionId`), invariants, and domain errors | Python standard library only |
| `application` | `app/src/application/` | Use cases (`ImportSessionUseCase`, `GetSessionUseCase`, `ListSessionsUseCase`, `SaveRecallNoteUseCase`, `LogProgressUseCase`, `ExportDataUseCase`) and `Protocol` ports (`SessionRepository`, `ProgressLogRepository`, `AudioStorage`, `AnkiExporter`, `SessionZipExporter`, `Clock`) | Python standard library and `domain` |
| `infrastructure` | `app/src/infrastructure/` | Runtime settings (`Settings`), structured JSON logging with secret redaction, and flat-file adapters (`FileSystemSessionRepository`, `CsvProgressRepository`, `FileSystemAudioStorage`, `AnkiTsvExporter`, `ZipSessionExporter`, `SystemClock`) | `application`, `domain`, stdlib, configured libraries (`pydantic-settings`) |
| `presentation` | `app/src/presentation/` | FastAPI app factory, request logging middleware, dependency wiring, HTTP routers (`health`, `/api/v1/sessions`, `/api/v1/export`, server-rendered web views), Pydantic schemas, Jinja2 templates, and vanilla CSS/JS static assets | `application`, `infrastructure`, `domain`, FastAPI/Starlette/Pydantic/Jinja2 |

```mermaid
flowchart LR
    P["presentation<br/>(FastAPI, Jinja2, schemas)"] --> A["application<br/>(use cases, Protocol ports)"]
    I["infrastructure<br/>(settings, logging, flat-file adapters)"] --> A
    A --> D["domain<br/>(entities, value objects, invariants)"]
    P --> D
    P --> I
    I --> D
```

### The Dependency Rule

Dependencies always point **inward** toward `domain`:

```text
presentation   -> application -> domain
infrastructure -> application -> domain
```

- `domain` knows nothing about HTTP, FastAPI, Pydantic, filesystems, CSV, or
  JSON serialization.
- `application` defines what it needs via `typing.Protocol` ports and
  orchestrates workflows using domain objects only. It never imports concrete
  adapters or web frameworks.
- `infrastructure` implements those ports against local files under
  `STUDY_DATA_DIR`.
- `presentation` acts as the composition root (`dependencies.py`), wiring
  concrete infrastructure adapters into use cases, validating external inputs
  (including stripping outer Markdown code fences from pasted JSON), and
  mapping domain errors to HTTP status codes or HTML error pages.

The rule is enforced automatically on every `make check` run by
[tests/unit/test_import_boundaries.py](../tests/unit/test_import_boundaries.py),
which parses the AST of every module under `domain/` and `application/` and
fails if any forbidden framework, HTTP client, or outer-layer module is
imported.

## Request & Persistence Flow

```text
Browser / HTTP client
  -> FastAPI router (presentation/routers/)
  -> Pydantic schema validation & fence stripping (presentation/parsing.py)
  -> Use case (application/use_cases/)
  -> Domain invariants (domain/)
  -> Port interface (application/ports/)
  -> Flat-file adapter (infrastructure/storage/)
  -> Atomic write (tempfile + fsync + os.replace) under STUDY_DATA_DIR
```

Optional audio synthesis stays completely outside the FastAPI process in the
standalone CLI [scripts/generate_audio.py](../scripts/generate_audio.py), which
caches per-turn MP3 clips and concatenates them into `audio.mp3` using local
`ffmpeg`/`ffprobe`.

## Flat-File Storage Layout

All persistent state lives as portable, human-readable UTF-8 files under
`STUDY_DATA_DIR` (default: `./study_data/`):

```text
study_data/
├── progress.csv
└── sessions/
    └── <session_id>/
        ├── content.json    # StudySession payload (plus server-managed has_audio, created_at)
        ├── notes.md        # optional closed-book free recall notes
        └── audio.<ext>     # optional uploaded/synthesized audio (.mp3, .wav, .m4a)
```

Key storage guarantees:

- **Path safety:** `SessionId` restricts IDs to
  `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$`, and `resolve_session_dir()` verifies
  resolved paths stay inside `study_data/sessions/`.
- **Crash-safe writes:** `atomic_write_bytes()` and `atomic_write_text()` write
  to a sibling temporary file, flush and `os.fsync()`, then atomically swap via
  `os.replace()`.
- **Portable exports:** `progress.csv` downloads directly, `anki.tsv` exports
  Anki Basic HTML flashcards (with `#separator:tab`, `#html:true`, and
  `#notetype:Basic` directives and 2 `Front`/`Back` columns), and `bundle.zip`
  packages a session folder (`content.json`, plus `notes.md` and `audio.<ext>`
  when present).
- **Seekable audio streaming:** `GET /api/v1/sessions/{session_id}/audio`
  handles HTTP `Range` requests (`206 Partial Content`, `416 Range Not
  Satisfiable`) without external media servers.

For exact field names, validation rules, and column ordering, see
[docs/CONTRACT.md](CONTRACT.md).

## Why LLM, SRS, and Databases Were Excluded from v1

These three exclusions from [docs/SCOPE.md](SCOPE.md) are intentional
engineering trade-offs to maximize daily study throughput and long-term data
portability:

1. **No in-app LLM API integration:** Running an LLM inside the server adds API
   key management, billing/rate-limit handling, prompt-tuning churn, and
   vendor lock-in before the study loop itself is proven. Keeping generation
   external via copy-paste templates in `prompts/` lets the learner use any
   frontier chatbot immediately with zero runtime cost or coupling.
2. **No built-in SRS / Anki scheduler:** Spaced-repetition algorithms (SM-2,
   FSRS) and review queues are already solved problems in Anki. Exporting clean
   tab-separated Basic HTML flashcards (`anki.tsv`) avoids rebuilding a review
   engine and keeps flashcards inside the learner's existing deck.
3. **No database server (flat files only):** A single-user local study tool
   handles dozens to hundreds of sessions, not concurrent transactions. Plain
   JSON, Markdown, and CSV files require zero migrations, zero background
   daemons, are trivially inspectable and backup-friendly (Git, rsync, ZIP),
   and can be pasted directly back into an external LLM to generate the next
   `i + 1` session. Because application use cases depend only on `Protocol`
   ports, a database adapter could be added later without touching `domain/` or
   `application/` if real-world usage ever demands it.

## Optional Containerized Execution

The repository ships a minimal `Dockerfile` and `compose.yaml` running a single
`api` service that mounts `./study_data:/app/study_data`. It is strictly
optional — running locally with `uv` (`make install && make run`) remains the
primary developer workflow.
