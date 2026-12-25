# Data Contract

This document freezes the stateless input JSON and output `.zip` bundle
contracts for `english-input-mvp` `v0.2.0`. No data is persisted to disk; every
request validates the input JSON and streams the generated `.zip` archive back
directly.

## Input Schema (`POST /api/v1/materials/generate`)

The endpoint accepts:

- Form-data (`application/x-www-form-urlencoded` or `multipart/form-data`) with
  required `payload_json` and optional `prompt_options_json` and
  `generated_prompt`.
- JSON (`application/json`) containing either:
  - a wrapper object `{"payload_json": "...", "prompt_options_json": "...", "generated_prompt": "..."}`, or
  - a raw study-material JSON object (`{"topic": ..., "target_level": ..., "turns": [...]}`).

When supplied as `payload_json`, leading/trailing whitespace and outer Markdown
code fences (for example, ```` ```json ... ``` ````) are stripped automatically
before parsing and validation.

Unknown extra fields inside the study material object are ignored during domain
validation, while the parsed JSON object is preserved inside
`artifacts/material.json`.

### Top-Level Fields

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `topic` | `string` | Yes | Non-empty after trimming whitespace. Used in PDF headers and slugified for the `.zip` filename. |
| `target_level` | `string` | Yes | Non-empty CEFR or level label (e.g., `B1`, `B2`, `C1`). |
| `noticing_focus` | `string \| null` | No | Optional grammar, discourse, or connected-speech feature to highlight in PDF headers. Blank strings normalize to `null`. |
| `turns` | `array<DialogueTurn>` | Yes | At least one turn. Each `order` value must be unique. |
| `exposure_metadata` | `ExposureMetadata \| null` | No | Optional structured pedagogical metadata (`keywords`, `tags`, `structures`, `vocabulary`, `pedagogical_notes`) written into `artifacts/exposure.json`. When omitted or incomplete, missing facets are extracted deterministically from `topic`, `target_level`, `noticing_focus`, and `{{c1::...}}` cloze targets. |

### `ExposureMetadata` Object (Optional)

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `keywords` | `array<string>` | No | Concise thematic keywords or subtopics. Deduplicated case-insensitively. |
| `tags` | `array<string>` | No | Concise categorization tags (e.g., `"workplace"`, `"dialogue"`, `"hedging"`). |
| `structures` | `array<string>` | No | English grammatical, linguistic, or discourse structures used in the material. |
| `vocabulary` | `array<string>` | No | Relevant words, collocations, phrasal verbs, or idioms. |
| `pedagogical_notes` | `string \| null` | No | Brief pedagogical observation for future *i + 1* generation. Blank strings normalize to `null`. |

### `DialogueTurn` Object

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `order` | `integer` | Yes | Positive integer (`>= 1`), unique within `turns`. Audio and PDFs sort turns by ascending `order`. |
| `speaker` | `string` | Yes | Non-empty speaker name (e.g., `Maya`, `David`, `Narrator`). |
| `tone_emotion` | `string \| null` | No | Optional delivery cue (e.g., `collaborative`, `calm`). Displayed in PDF worksheets when present. Blank strings normalize to `null`. |
| `pace` | `string \| null` | No | Optional pace cue (e.g., `slow`, `natural`, `fast`). Blank strings normalize to `null`. |
| `text` | `string` | Yes | Non-empty clean spoken transcript with **no** Audio Tags and **no** SSML. Used as the audio fallback when `tts_text` is omitted. |
| `tts_text` | `string \| null` | No | Optional expressive TTS script containing the exact spoken words of `text` enriched with ElevenLabs inline `[...]` Audio Tags (e.g., `[sighs]`, `[whispering, tense]`) and natural punctuation (`...`, `—`, `ALL CAPS`). Blank strings normalize to `null`. When synthesizing with a non-tag-capable model (e.g., `eleven_multilingual_v2`, `eleven_flash_v2_5`, `eleven_turbo_v2_5`), bracketed tags are stripped automatically so they are never read aloud. |
| `slash_reading` | `string` | Yes | Non-empty clean phrase-chunked version using `/` delimiters, rendered in `02_full_text_slash_reading.pdf`. Any leaked `[...]` Audio Tags are stripped defensively before rendering. |
| `cloze_text` | `string` | Yes | Non-empty clean dictation cloze version using `{{c1::...}}` (or `{{c1::...::hint}}`) markers, rendered as writable blank lines (`____________`) in `01_dictation_cloze.pdf`. Any leaked `[...]` Audio Tags are stripped defensively before rendering. |
| `voice_profile` | `string \| null` | No | Optional voice slot label from the four fixed presets below. Falls back to `ELEVENLABS_DEFAULT_VOICE_ID` if unset or unmapped. Blank strings normalize to `null`. |

### ElevenLabs Audio Tags Rules & Model Gating

- **Supported models (tags preserved):** `eleven_v4` (default), `eleven_v4_turbo`,
  `eleven_v3`, and `eleven_v3_conversational`.
- **Legacy models (tags automatically stripped):** `eleven_multilingual_v2`,
  `eleven_flash_v2_5`, `eleven_turbo_v2_5`, and any model outside the allowlist.
- **Authoring rules:** Wrap short cues in square brackets immediately before
  the words they affect (never put spoken words inside `[...]`, never use SSML
  like `<break time="1s"/>`, and keep tags restrained — typically 1–2 cues per
  turn). Tags persist across subsequent words in the turn until overridden.
- **Backward compatibility:** Older JSON payloads that omit `tts_text` remain
  fully valid; audio synthesis falls back cleanly to `text`.
- **Spotless PDF guarantee:** Both generated PDFs strip any accidentally leaked
  `[...]` Audio Tags across printable fields (`topic`, `noticing_focus`,
  `speaker`, `tone_emotion`, `pace`, `cloze_text`, and `slash_reading`) while
  preserving numeric references (e.g., `[1]`), cloze blanks (`____________`),
  and slash-reading separators (`/`).

### Fixed Voice Slot Profiles (`voice_slot_A` – `voice_slot_D`)

| Slot | Environment Variable | Voice Profile |
| --- | --- | --- |
| `voice_slot_A` | `ELEVENLABS_VOICE_SLOT_A` | Male, young adult (aged 20–30) |
| `voice_slot_B` | `ELEVENLABS_VOICE_SLOT_B` | Female, young adult (aged 20–30) |
| `voice_slot_C` | `ELEVENLABS_VOICE_SLOT_C` | Male, mature adult (40s–50s+) |
| `voice_slot_D` | `ELEVENLABS_VOICE_SLOT_D` | Female, mature adult (40s–50s+) |

The Prompt Builder only asks the user for `speakers_count` (`1` to `4`) and
instructs the external AI chatbot to cast the most fitting distinct slot(s) for
the roles and scenario.

### Removed Legacy Fields (M5)

The following fields from `v0.1.0` are no longer part of the contract:
`session_id`, `anki_candidates`, `speaking_prompt`, `writing_prompt`,
`wcf_focus`, `has_audio`, `created_at`, `start_sec`, `end_sec`, `notes.md`,
and `progress.csv`.

---

## Complete Worked Examples

### Dialogue Example (2 Speakers)

```json
{
  "topic": "Negotiating deadlines in a sprint review",
  "target_level": "B2",
  "noticing_focus": "Hedging expressions and conditional boundary setting",
  "turns": [
    {
      "order": 1,
      "speaker": "Maya",
      "tone_emotion": "slightly hesitant",
      "pace": "natural",
      "text": "Could we push the demo back to Friday so we have time to polish the onboarding flow?",
      "tts_text": "[slightly hesitant] Could we push the demo back to Friday... so we have time to polish the onboarding flow?",
      "slash_reading": "Could we push / the demo back to Friday / so we have time / to polish the onboarding flow?",
      "cloze_text": "Could we {{c1::push the demo back}} to Friday so we have time to {{c1::polish}} the onboarding flow?",
      "voice_profile": "voice_slot_B"
    },
    {
      "order": 2,
      "speaker": "David",
      "tone_emotion": "calm and experienced",
      "pace": "natural",
      "text": "That works for me, as long as we lock the scope before the end of the day.",
      "tts_text": "[calm, reassuring] That works for me, as long as we lock the scope before the end of the day.",
      "slash_reading": "That works for me, / as long as we lock the scope / before the end of the day.",
      "cloze_text": "That works for me, {{c1::as long as}} we {{c1::lock the scope}} before the end of the day.",
      "voice_profile": "voice_slot_C"
    }
  ]
}
```

### Monologue Example (1 Speaker)

```json
{
  "topic": "Why small daily habits compound over time",
  "target_level": "B1",
  "noticing_focus": "Cause-and-effect connectors and contractions",
  "turns": [
    {
      "order": 1,
      "speaker": "Elena",
      "tone_emotion": "warm and reflective",
      "pace": "slow",
      "text": "You don't need an hour a day to build a real skill. Even ten focused minutes can add up faster than you think.",
      "tts_text": "[warm, reflective] You don't need an hour a day to build a real skill... Even ten focused minutes can add up faster than you think.",
      "slash_reading": "You don't need / an hour a day / to build a real skill. / Even ten focused minutes / can add up / faster than you think.",
      "cloze_text": "You don't need an hour a day to {{c1::build a real skill}}. Even ten focused minutes can {{c1::add up}} faster than you think.",
      "voice_profile": "voice_slot_D"
    }
  ]
}
```

---

## Output `.zip` Bundle Contract

On success, `POST /api/v1/materials/generate` returns:

- **Status:** `200 OK`
- **Content-Type:** `application/zip`
- **Content-Disposition:** `attachment; filename="<topic-slug>.zip"`

```text
<topic-slug>.zip
├── audio.mp3
├── 01_dictation_cloze.pdf
├── 02_full_text_slash_reading.pdf
└── artifacts/
    ├── prompt_options.json        # included when supplied (always sent by the web UI)
    ├── prompt.txt                 # included when supplied (always sent by the web UI)
    ├── material.json              # formatted study material JSON from the AI chatbot
    ├── exposure.json              # structured exposure history record (status: "generated")
    └── audio_parts/
        ├── turn_01.mp3            # partial MP3 clip for each turn (ascending order)
        └── ...
```

| Entry | Format | Description |
| --- | --- | --- |
| `audio.mp3` | MP3 (`audio/mpeg`) | Synthesized monologue or multi-speaker dialogue concatenated in ascending turn order with configurable pause gaps. |
| `01_dictation_cloze.pdf` | A4 PDF | Print- and tablet-friendly dictation worksheet with header metadata, numbered turns, speaker/tone cues, and writable blank lines (`____________`). |
| `02_full_text_slash_reading.pdf` | A4 PDF | Print- and tablet-friendly answer key and parallel/slash reading sheet with header metadata, numbered turns, speaker/tone cues, and `slash_reading` text. |
| `artifacts/prompt_options.json` | JSON (optional) | Selected Prompt Builder options (`topic`, `target_level`, `speakers_count`, `turns_count`, `noticing_focus`, `expressive_audio`, `use_exposure_history`, `extra_instructions`) when supplied. |
| `artifacts/prompt.txt` | UTF-8 text (optional) | Final assembled prompt sent to the external AI chatbot when supplied. |
| `artifacts/material.json` | JSON | Pretty-printed study material JSON (with any outer Markdown fences stripped). |
| `artifacts/exposure.json` | JSON | Individual structured exposure JSON artifact (`schema_version`, `session_id`, `date`, `created_at`, `exposure_status`, `topic`, `target_level`, `format`, `speakers_count`, `turns_count`, `noticing_focus`, `keywords`, `tags`, `structures`, `vocabulary`, `pedagogical_notes`, `metadata_source`). Always starts as `"generated"` — records exposure, never mastery. |
| `artifacts/audio_parts/turn_XX.mp3` | MP3 (`audio/mpeg`) | Individual synthesized clip for each turn in ascending order (preserved for reuse or re-mixing). |

## Exposure History Compilation (`POST /api/v1/history/compile`)

Strictly stateless endpoint that accepts either a JSON array of exposure record
objects or `{"records": [...]}` and returns a single compiled Markdown file:

- **Status:** `200 OK`
- **Content-Type:** `text/markdown; charset=utf-8`
- **Content-Disposition:** `attachment; filename="exposure_history.md"`

The compiler deduplicates keywords, tags, structures, and vocabulary
case-insensitively with frequency counts, status breakdowns (`exposed` vs.
`generated`), and last-seen dates, synthesizes recurring pedagogical notes by
structure/theme, and explicitly states that the file records **exposure** rather
than guaranteed mastery.

No records are stored on the server; the web UI saves each bundle's
`artifacts/exposure.json` record in browser **IndexedDB** so learners can query,
toggle status (`generated` <-> `exposed`), import/export individual JSON files,
and compile `exposure_history.md` for manual attachment to external AI chatbots.

## Error Responses

| Status | Code | Meaning |
| --- | --- | --- |
| `400` | `INVALID_JSON` | Blank, malformed, or non-object JSON payload. |
| `422` | `VALIDATION_ERROR` / `DOMAIN_ERROR` | Schema constraint violation or domain invariant error (e.g., empty `turns`, duplicate `order`). |
| `502` | `AUDIO_SYNTHESIS_ERROR` | Upstream ElevenLabs API error or `ffmpeg` concatenation failure. |
| `503` | `AUDIO_CONFIGURATION_ERROR` | Missing `ELEVENLABS_API_KEY` or unresolvable voice ID for a turn. |
