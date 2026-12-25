# english-input-mvp

Local-first, **stateless** FastAPI tool for generating offline English study
materials:

1. **Build a configurable prompt** for external AI chatbots (monologue or
   dialogue, speaker count, turn count, target level, noticing focus, and extra
   instructions).
2. **Paste the chatbot's JSON** and download a ready-to-study `.zip` bundle
   containing:
   - `audio.mp3` — synthesized via ElevenLabs TTS;
   - `01_dictation_cloze.pdf` — printable/tablet dictation cloze worksheet;
   - `02_full_text_slash_reading.pdf` — full-text slash-reading sheet and
     answer key;
   - `artifacts/` — preserved workflow files (`prompt_options.json`,
     `prompt.txt`, `material.json`, `exposure.json`, and
     `audio_parts/turn_XX.mp3`).

3. **Track exposure history (*i + 1*)** in the **Exposure History** tab:
   each bundle's `artifacts/exposure.json` is saved locally in browser
   **IndexedDB** (keeping the FastAPI server 100% stateless). Filter records,
   toggle status (`generated` ↔ `exposed`), import/export individual JSON
   files, and compile a deduplicated `exposure_history.md` via stateless
   `POST /api/v1/history/compile`. When starting a new prompt in Step 1, check
   **Use exposure history (i + 1)** and manually attach `exposure_history.md`
   to your external AI chatbot.

> **Status:** Milestone **M5 (Pivot to Stateless Material Generator, `v0.2.0`)**
> implementation is complete. Manual end-to-end verification with an external
> chatbot and live ElevenLabs audio synthesis remains before tagging `v0.2.0`.
> See [MILESTONES.md](MILESTONES.md).

## Non-Negotiable Boundaries

- **No LLM API inside the app** — generate material externally with
  [prompts/study_material.md](prompts/study_material.md). Only ElevenLabs TTS
  runs inside the backend audio adapter (and it is optional to boot the app).
- **Stateless** — zero databases, zero `study_data/`, zero `progress.csv`, zero
  `notes.md`. Everything runs in memory (auto-cleaned temp dirs are used only
  when invoking `ffmpeg` to join multi-turn audio).
- **No Anki integration** — flashcards and spaced repetition are handled
  externally.
- **No study-execution UI** — study offline on printed paper or a tablet using
  the downloaded `.zip` bundle.

Full details live in [docs/SCOPE.md](docs/SCOPE.md).

## Clean Architecture Overview

Source code under `app/src/` follows four inward-pointing layers:

| Layer | Responsibility | Depends on |
| --- | --- | --- |
| `domain` | Pure entities (`StudyMaterial`, `DialogueTurn`), invariants, domain errors | Python standard library only |
| `application` | `GenerateStudyBundleUseCase`, `Protocol` ports, application errors | `domain` |
| `infrastructure` | `Settings`, structured logging, ElevenLabs audio adapter, `fpdf2` renderer, in-memory ZIP packager | `application`, `domain` |
| `presentation` | FastAPI app, routers, Pydantic schemas, prompt builder, Jinja2 templates, vanilla CSS/JS | `application`, `infrastructure`, `domain` |

```text
presentation -> application -> domain
infrastructure -> application -> domain
```

Automated checks in
[tests/unit/test_import_boundaries.py](tests/unit/test_import_boundaries.py)
ensure `domain` and `application` remain free of web frameworks, Pydantic, and
HTTP clients.

## Quickstart

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- `ffmpeg` on `PATH` (required only for concatenating multi-turn dialogues;
  single-turn monologues work without `ffmpeg`)

### 1. Configure environment variables

```bash
cp .env.example .env
```

The FastAPI server boots and serves the **Prompt Builder** even with no `.env`
file or `ELEVENLABS_API_KEY`. To enable `.zip` audio synthesis, fill in your
ElevenLabs credentials and voice IDs in `.env`:

```bash
ELEVENLABS_API_KEY=your_api_key
ELEVENLABS_VOICE_SLOT_A=<YOUNG_MALE_20_30_VOICE_ID>
ELEVENLABS_VOICE_SLOT_B=<YOUNG_FEMALE_20_30_VOICE_ID>
ELEVENLABS_VOICE_SLOT_C=<MATURE_MALE_VOICE_ID>
ELEVENLABS_VOICE_SLOT_D=<MATURE_FEMALE_VOICE_ID>
ELEVENLABS_DEFAULT_VOICE_ID=<FALLBACK_VOICE_ID>
ELEVENLABS_MODEL_ID=eleven_v4
ELEVENLABS_OUTPUT_FORMAT=mp3_44100_128
ELEVENLABS_PAUSE_SEC=0.45
# Optional voice_settings overrides (leave blank for model defaults):
# Note: ELEVENLABS_STYLE and ELEVENLABS_SPEED apply only to legacy v2/v2.5
# models and are ignored automatically on eleven_v4* / eleven_v3*.
# On eleven_v3*, ELEVENLABS_STABILITY snaps to 0.0, 0.5, or 1.0.
ELEVENLABS_STABILITY=
ELEVENLABS_SIMILARITY_BOOST=
ELEVENLABS_STYLE=
ELEVENLABS_SPEED=
```

### Expressive Audio Tags & Model Compatibility

The default model (`eleven_v4`) supports ElevenLabs inline **Audio Tags**
(short performance cues in square brackets such as `[sighs]`, `[whispers]`, or
`[whispering, tense]`) passed via the optional `tts_text` field on each turn:

- **Audio-Tag-capable models (tags preserved):** `eleven_v4` (default; highest
  expressiveness and tag adherence), `eleven_v4_turbo` (low-latency, roughly
  half the list character rate), `eleven_v3`, and `eleven_v3_conversational`.
- **Legacy models (tags stripped automatically):** `eleven_multilingual_v2`,
  `eleven_flash_v2_5`, `eleven_turbo_v2_5`, and any model outside the allowlist
  never receive bracketed tags so cues are never spoken aloud.
- **Clean worksheets guaranteed:** Both `01_dictation_cloze.pdf` and
  `02_full_text_slash_reading.pdf` defensively strip `[...]` Audio Tags before
  rendering, keeping printable study sheets free of synthesis cues.
- **Per-turn synthesis:** Audio synthesis uses
  `POST /v1/text-to-speech/{voice_id}` per turn (rather than
  `/v1/text-to-dialogue`) so `artifacts/audio_parts/turn_XX.mp3`, deterministic
  `ELEVENLABS_PAUSE_SEC` gaps, and legacy fallback models all stay supported.
- **Prompt Builder control:** Toggle **Expressive ElevenLabs Audio Tags** in
  Step 1 (enabled by default) to ask the external chatbot for restrained,
  natural cues in `tts_text` without SSML.

The four fixed voice slots represent:

- `voice_slot_A` (`ELEVENLABS_VOICE_SLOT_A`) — male, young adult (20–30);
- `voice_slot_B` (`ELEVENLABS_VOICE_SLOT_B`) — female, young adult (20–30);
- `voice_slot_C` (`ELEVENLABS_VOICE_SLOT_C`) — male, mature adult;
- `voice_slot_D` (`ELEVENLABS_VOICE_SLOT_D`) — female, mature adult.

The Prompt Builder only asks how many speakers (`1`–`4`) to include and lets the
external AI choose the best matching distinct slot(s). `ELEVENLABS_DEFAULT_VOICE_ID`
acts as a fallback if a turn omits `voice_profile` or references an unset slot.

### 2. Install dependencies

```bash
make install
```

### 3. Run the quality gate and start the server

```bash
make check
make test-integration
make run
```

Open:

- **Web UI (Prompt Builder + ZIP Generator):** `http://127.0.0.1:8000/`
- **Interactive OpenAPI docs:** `http://127.0.0.1:8000/docs`
- **Health check:** `http://127.0.0.1:8000/health`

### Optional Docker Setup

The container image is completely stateless (no volume mounts) and includes
`ffmpeg` and `prompts/`:

```bash
docker compose up --build
```

Override the port with `PORT=<n>`. If `.env` exists in the repo root, Compose
loads it automatically (`required: false`).

## Optional Audio CLI Wrapper

To synthesize audio directly from a JSON file matching
[docs/CONTRACT.md](docs/CONTRACT.md) without running the web server, use the
thin CLI wrapper [scripts/generate_audio.py](scripts/generate_audio.py):

```bash
uv run python scripts/generate_audio.py path/to/material.json path/to/audio.mp3
```

Optional flags (`--env-file`, `--voice-map SLOT=VOICE_ID`, `--default-voice`,
`--model-id`, `--output-format`, `--pause-sec`) override `.env` defaults.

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
│   ├── domain/              # Pure entities and invariants
│   ├── application/         # Use cases, errors, and Protocol ports
│   ├── infrastructure/      # Settings, logging, ElevenLabs, PDF, ZIP adapters
│   └── presentation/        # FastAPI routers, schemas, templates, static
├── docs/                    # Scope guardrails, contract, architecture
├── prompts/                 # External LLM prompt template (study_material.md)
├── scripts/                 # Thin CLI wrapper (generate_audio.py)
└── tests/
    ├── unit/                # Fast isolated tests and import-boundary checks
    └── integration/         # HTTP route and prompt-template tests
```

## Documentation

- [docs/SCOPE.md](docs/SCOPE.md) — non-negotiable stateless boundaries
- [docs/CONTRACT.md](docs/CONTRACT.md) — input JSON and output `.zip` contract
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Clean Architecture layers and bundle flow
- [MILESTONES.md](MILESTONES.md) — M0–M5 status and exit criteria
- [AGENTS.md](AGENTS.md) — coding-agent instructions and architecture rules
- [CONTRIBUTING.md](CONTRIBUTING.md) — branching model, local checks, and contribution workflow

## License

This project is licensed under the [MIT License](LICENSE).
