# Architecture

`english-input-mvp` is a local-first, single-user, **stateless** FastAPI tool
built around **Clean Architecture**. Instead of storing study sessions or
running an interactive study workspace in the browser, it focuses exclusively on
building prompts for external AI chatbots and packaging synthesized audio,
printable PDF worksheets, and workflow artifacts into an in-memory `.zip`
bundle.

## Clean Architecture Layers

All runtime source code lives under `app/src/` and is organized into four
layers:

| Layer | Path | Responsibility | Allowed imports |
| --- | --- | --- | --- |
| `domain` | `app/src/domain/` | Pure entities (`StudyMaterial`, `DialogueTurn` with optional `tts_text`, `ExposureMetadata`, `ExposureRecord`), invariants, audio-tag sanitization (`strip_audio_tags`), exposure extraction/Markdown compiler (`build_exposure_record`, `compile_exposure_history_markdown`), and domain errors (`DomainError`, `InvalidStudyMaterialError`) | Python standard library only |
| `application` | `app/src/application/` | Use case (`GenerateStudyBundleUseCase`, `BundleArtifactsInput`), `Protocol` ports (`AudioSynthesizer`, `PdfRenderer`, `BundlePackager`, `SynthesizedAudio`), and application errors (`AudioConfigurationError`, `AudioSynthesisError`) | Python standard library and `domain` |
| `infrastructure` | `app/src/infrastructure/` | Runtime settings (`Settings`), structured JSON logging with secret redaction, `ElevenLabsAudioSynthesizer`, `FpdfStudyPdfRenderer`, and `InMemoryZipPackager` | `application`, `domain`, stdlib, configured libraries (`pydantic-settings`, `fpdf2`) |
| `presentation` | `app/src/presentation/` | FastAPI app factory, correlation-ID request logging middleware, dependency wiring, routers (`health`, `/api/v1/materials/generate`, `GET /`), Pydantic schemas, prompt template builder, Jinja2 templates, and vanilla CSS/JS static assets | `application`, `infrastructure`, `domain`, FastAPI/Starlette/Pydantic/Jinja2 |

```mermaid
flowchart LR
    P["presentation<br/>(FastAPI, Jinja2, schemas)"] --> A["application<br/>(GenerateStudyBundleUseCase, ports)"]
    I["infrastructure<br/>(ElevenLabs, fpdf2, ZIP, settings)"] --> A
    A --> D["domain<br/>(StudyMaterial, DialogueTurn)"]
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

- `domain` knows nothing about HTTP, FastAPI, Pydantic, PDFs, audio APIs, or
  JSON serialization.
- `application` defines what it needs via `typing.Protocol` ports and
  orchestrates workflows using domain objects only.
- `infrastructure` implements those ports using ElevenLabs TTS (plus `ffmpeg`
  for multi-turn concatenation), `fpdf2` for pure-Python A4 PDFs, and
  `io.BytesIO` + `zipfile` for in-memory packaging.
- `presentation` acts as the composition root (`dependencies.py`), validating
  pasted JSON (stripping outer Markdown code fences), wiring adapters into the
  use case, forwarding optional Prompt Builder artifacts, and mapping errors to
  HTTP status codes (`400`, `422`, `502`, `503`).

The rule is enforced automatically on every `make check` run by
[tests/unit/test_import_boundaries.py](../tests/unit/test_import_boundaries.py).

## Stateless Generation Flow

```mermaid
flowchart TD
    U["Learner (Browser)"] --> PB["1. Prompt Builder<br/>(GET / + prompts/study_material.md, 1-4 speakers, slots A-D)"]
    PB --> LLM["External AI Chatbot<br/>(Gemini / Claude / ChatGPT)"]
    LLM --> JSON["Pasted JSON<br/>(raw or Markdown-fenced)"]
    JSON --> API["2. POST /api/v1/materials/generate<br/>(strip fences + Pydantic + StudyMaterial + optional prompt artifacts)"]
    API --> UC["GenerateStudyBundleUseCase"]
    UC --> AUD["ElevenLabsAudioSynthesizer<br/>(audio.mp3 + artifacts/audio_parts/turn_XX.mp3)"]
    UC --> PDF["FpdfStudyPdfRenderer<br/>(01_dictation_cloze.pdf & 02_full_text_slash_reading.pdf)"]
    AUD --> ZIP["InMemoryZipPackager<br/>(io.BytesIO)"]
    PDF --> ZIP
    ZIP --> DL["3. HTTP 200 application/zip<br/>(<topic-slug>.zip)"]
```

Key architectural guarantees:

- **Zero disk persistence:** no database, no `study_data/`, no `progress.csv`,
  and no `notes.md`. Turn MP3s created during multi-turn `ffmpeg` concatenation
  live inside an auto-cleaned `tempfile.TemporaryDirectory` and are deleted
  before the HTTP response is returned.
- **Preserved workflow artifacts inside the ZIP:** each archive keeps the
  ready-to-study deliverables at the root alongside `artifacts/material.json`,
  `artifacts/exposure.json`, `artifacts/audio_parts/turn_XX.mp3`, and (when
  supplied) `artifacts/prompt_options.json` and `artifacts/prompt.txt` for
  future reuse.
- **Browser-local exposure history (server stays stateless):** the web UI reads
  `artifacts/exposure.json` directly from the generated `.zip` using native
  `DecompressionStream` and stores individual records in **IndexedDB** (with
  query/filter, `generated` <-> `exposed` status toggle, individual JSON
  import/export, and a stateless `POST /api/v1/history/compile` endpoint that
  returns a deduplicated `exposure_history.md` for manual *i + 1* attachment).
- **Four fixed voice profiles:** `voice_slot_A` (male, 20–30), `voice_slot_B`
  (female, 20–30), `voice_slot_C` (male, mature), and `voice_slot_D` (female,
  mature), letting the external AI cast the right voices for 1–4 speakers.
- **Safe startup without secrets:** `ELEVENLABS_API_KEY` is optional so the
  server boots and serves the Prompt Builder even with no `.env` file. Audio
  endpoints return an explicit `503` error if synthesis is invoked without
  credentials or a matching voice ID.
- **Secret redaction:** `Settings.secret_values()` feeds the structured JSON
  logger, and `redact_secret()` scrubs the API key from all upstream error
  messages.
- **Pure-Python PDFs:** `fpdf2` renders A4 worksheets without Chromium, GTK, or
  external system fonts, defensively stripping any leaked `[...]` Audio Tags
  and sanitizing smart typography to keep printed and tablet layouts clean.
- **Model-gated ElevenLabs Audio Tags:** `ElevenLabsAudioSynthesizer` defaults
  to `eleven_v4` over per-turn `POST /v1/text-to-speech/{voice_id}` (preserving
  `artifacts/audio_parts/turn_XX.mp3`, deterministic pause gaps, and fallback
  models). A single allowlist (`AUDIO_TAG_SUPPORTED_MODELS` /
  `model_supports_audio_tags`) preserves `[...]` cues on `eleven_v4*` and
  `eleven_v3*`, strips them automatically on legacy models so tags are never
  spoken aloud, drops unsupported `style`/`speed` overrides on v3/v4, and snaps
  continuous `stability` values to discrete presets (`0.0`, `0.5`, `1.0`) on
  `eleven_v3*`.
- **ZIP contract:** see [docs/CONTRACT.md](CONTRACT.md) for the complete layout
  of root deliverables and `artifacts/`.

## Optional CLI Wrapper & Containerized Run

- [scripts/generate_audio.py](../scripts/generate_audio.py) is a thin CLI
  wrapper that reuses `ElevenLabsAudioSynthesizer` directly without duplicating
  HTTP or concatenation logic.
- [Dockerfile](../Dockerfile) and [compose.yaml](../compose.yaml) ship a
  stateless single-service container (no volume mounts) with `ffmpeg` installed
  and `prompts/` bundled into the image.
