# Data Contract

This document freezes the flat-file data contracts for `english-input-mvp`
`v0.1.0`. All state lives as human-readable UTF-8 files under `STUDY_DATA_DIR`
(default: `./study_data/`).

## Storage Layout

```text
study_data/
├── progress.csv
└── sessions/
    └── <session_id>/
        ├── content.json
        ├── notes.md        # optional (created via POST /api/v1/sessions/{id}/recall)
        └── audio.<ext>     # optional (.mp3, .wav, or .m4a)
```

---

## `content.json` Schema

Each imported session is stored at `study_data/sessions/<session_id>/content.json`.

When importing via `POST /api/v1/sessions`, the `payload_json` form field may
include leading/trailing whitespace or an outer Markdown code fence
(for example, ```` ```json ... ``` ````). The API strips those wrappers before
parsing and validating the JSON object.

### Top-Level Fields

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `session_id` | `string` | Persisted | Random unique UUIDv4 assigned automatically by the server on import. Optional on import input (if supplied explicitly by an API client, must match `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` and be unique). |
| `topic` | `string` | Yes | Non-empty after trimming whitespace. |
| `target_level` | `string` | Yes | Non-empty CEFR or level label (e.g., `B1`, `B2`, `C1`). |
| `noticing_focus` | `string` | Yes | Non-empty description of the grammar, discourse, or lexical feature to notice. |
| `turns` | `array<DialogueTurn>` | Yes | At least one turn. Each `order` value must be unique. |
| `speaking_prompt` | `string` | Yes | Non-empty spoken output prompt linked to the session. |
| `writing_prompt` | `string` | Yes | Non-empty written output prompt linked to the session. |
| `wcf_focus` | `string` | Yes | Non-empty Written Corrective Feedback focus area. |
| `anki_candidates` | `array<AnkiCandidate>` | No | Defaults to `[]`. Exportable monolingual contextual flashcards in Basic HTML format. |
| `has_audio` | `boolean` | Persisted | Managed by the server on import (`true` when an audio file was uploaded). Ignored on import input. |
| `created_at` | `string` (ISO 8601) | Persisted | UTC timestamp assigned by the server on import. Ignored on import input. |

### `DialogueTurn` Object

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `order` | `integer` | Yes | Positive integer (`>= 1`), unique within `turns`. |
| `speaker` | `string` | Yes | Non-empty speaker name (e.g., `Maya`, `Liam`). |
| `tone_emotion` | `string` | Yes | Non-empty delivery cue (e.g., `collaborative`, `calm`). |
| `pace` | `string` | Yes | Non-empty pace cue (e.g., `slow`, `natural`, `fast`). |
| `text` | `string` | Yes | Non-empty full transcript of the spoken turn. |
| `slash_reading` | `string` | Yes | Non-empty phrase-chunked version using `/` delimiters. |
| `cloze_text` | `string` | Yes | Non-empty dictation cloze version (typically using Anki `{{c1::...}}` syntax). |
| `voice_profile` | `string \| null` | No | Optional voice slot label for `scripts/generate_audio.py` (e.g., `voice_slot_A`). Blank strings normalize to `null`. |
| `start_sec` | `number \| null` | No | Optional finite non-negative start timestamp in seconds. |
| `end_sec` | `number \| null` | No | Optional finite non-negative end timestamp in seconds. If both are set, `end_sec >= start_sec`. |

### `AnkiCandidate` Object (Session & Standalone Export)

Used both inside `content.json` (`anki_candidates`) and as a standalone JSON
array sent to `POST /api/v1/export/anki.tsv`.

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `front_sentence` | `string` | Yes | Non-empty full English sentence with exactly one `<b>...</b>` highlight and zero cloze markers (`{{c1::...}}`). Must not contain `\t`, `\r`, or `\n`. |
| `target_chunk` | `string` | Yes | Non-empty target expression matching the text inside `<b>...</b>`. Must not contain `\t`, `\r`, or `\n`. |
| `pronunciation_ipa` | `string` | Yes | Non-empty General American IPA wrapped in `<b>/.../</b>`. Must not contain `\t`, `\r`, or `\n`. |
| `synonyms` | `string` | No | Comma-separated English contextual equivalents, or `""` if none apply directly. Defaults to `""`. Must not contain `\t`, `\r`, or `\n`. |
| `usage_explanation` | `string` | Yes | Non-empty concise English explanation of function, purpose, and nuance. Must not contain `\t`, `\r`, or `\n`. |
| `audio_turn_order` | `integer \| null` | No | Optional positive integer referencing an existing `turns[].order` (used for session-scoped cards). |

### Complete Worked Example

```json
{
  "session_id": "2026-W52-D01",
  "topic": "Negotiating deadlines",
  "target_level": "B2",
  "noticing_focus": "Hedging expressions and conditional boundary setting",
  "turns": [
    {
      "order": 1,
      "speaker": "Maya",
      "tone_emotion": "collaborative",
      "pace": "natural",
      "text": "Could we push the demo back to Friday so we have time to polish the onboarding flow?",
      "slash_reading": "Could we push / the demo back to Friday / so we have time / to polish the onboarding flow?",
      "cloze_text": "Could we {{c1::push the demo back}} to Friday so we have time to {{c1::polish}} the onboarding flow?",
      "voice_profile": "voice_slot_A",
      "start_sec": 0.0,
      "end_sec": 4.2
    },
    {
      "order": 2,
      "speaker": "Liam",
      "tone_emotion": "calm",
      "pace": "natural",
      "text": "That works for me, as long as we lock the scope before the end of the day.",
      "slash_reading": "That works for me, / as long as we lock the scope / before the end of the day.",
      "cloze_text": "That works for me, {{c1::as long as}} we {{c1::lock the scope}} before the end of the day.",
      "voice_profile": "voice_slot_B",
      "start_sec": 4.7,
      "end_sec": 8.4
    }
  ],
  "speaking_prompt": "Negotiate a two-day extension on a project deliverable while protecting quality.",
  "writing_prompt": "Write a 4-sentence Slack update confirming the new deadline and scope boundaries.",
  "wcf_focus": "Modal verbs and first conditional structures",
  "anki_candidates": [
    {
      "front_sentence": "Could we <b>push the demo back</b> to Friday so we have time to polish the onboarding flow?",
      "target_chunk": "push the demo back",
      "pronunciation_ipa": "<b>/pʊʃ ðə ˈdɛmoʊ bæk/</b>",
      "synonyms": "delay the demo, reschedule the demo",
      "usage_explanation": "Soft, conversational way to ask to move a planned event to a later date or time.",
      "audio_turn_order": 1
    },
    {
      "front_sentence": "That works for me, <b>as long as</b> we lock the scope before the end of the day.",
      "target_chunk": "as long as",
      "pronunciation_ipa": "<b>/æz lɔːŋ æz/</b>",
      "synonyms": "",
      "usage_explanation": "Sets a clear practical condition for agreement in a softer tone than 'only if'.",
      "audio_turn_order": 2
    }
  ],
  "has_audio": true,
  "created_at": "2026-12-23T18:00:00+00:00"
}
```

---

## `notes.md` Format

Closed-book free recall notes are persisted verbatim as UTF-8 Markdown at
`study_data/sessions/<session_id>/notes.md`. Windows (`\r\n`) and legacy Mac
(`\r`) line endings are normalized to `\n`.

---

## Audio Files

Optional uploaded or synthesized audio is stored inside the session folder as
`audio.<ext>`.

- Allowed extensions: `.mp3` (`audio/mpeg`), `.wav` (`audio/wav`), `.m4a` (`audio/mp4`).
- `GET /api/v1/sessions/{session_id}/audio` supports HTTP byte-range requests
  (`Accept-Ranges: bytes`, `206 Partial Content`, `416 Range Not Satisfiable`)
  for instant seeking in the browser audio player.

---

## `progress.csv` Schema

Cumulative study history is stored at `study_data/progress.csv` as UTF-8 CSV
with LF (`\n`) line endings and standard minimal RFC 4180 quoting. The header
row is created automatically on first write (and returned alone by
`GET /api/v1/export/progress.csv` when no entries exist yet).

Writes are atomic (temporary file + `os.fsync` + `os.replace`) so interrupted
appends cannot corrupt prior history.

### Column Definitions (in exact order)

| # | Column | Type | Required | Description / Default |
| --- | --- | --- | --- | --- |
| 1 | `date` | ISO 8601 date (`YYYY-MM-DD`) | Yes | Study date. Defaults to current UTC date when omitted in `POST /api/v1/sessions/{id}/log`. |
| 2 | `session_id` | `string` | Yes | Identifier of the linked study session. |
| 3 | `topic` | `string` | Yes | Non-empty topic label. Defaults to the session's `topic`. |
| 4 | `structures_seen` | `string` | No | Expressions, grammar structures, or collocations noticed. Defaults to `""`. |
| 5 | `listening_gaps` | `string` | No | Missed words, connected speech, or weak forms noticed during dictation. Defaults to `""`. |
| 6 | `speaking_errors` | `string` | No | Friction points or errors from shadowing/speaking output. Defaults to `""`. |
| 7 | `writing_errors` | `string` | No | Friction points or errors from free recall/writing output. Defaults to `""`. |
| 8 | `wcf_focus` | `string` | No | Written Corrective Feedback focus. Defaults to the session's `wcf_focus`. |
| 9 | `shadowing_pct` | `number` | Yes | Finite number in `[0, 100]` recording final shadowing accuracy/comfort percentage. |
| 10 | `notes` | `string` | No | Free-form reflection notes. Defaults to `""`. |

### Example `progress.csv`

```csv
date,session_id,topic,structures_seen,listening_gaps,speaking_errors,writing_errors,wcf_focus,shadowing_pct,notes
2026-12-23,2026-W52-D01,Negotiating deadlines,"push back, as long as",weak form of 'could',missed linking in 'lock the scope',article omission,Modal verbs and first conditional structures,87.5,Smooth on round 4
```

---

## Export Endpoints

| Endpoint | Content-Type | Filename | Format Details |
| --- | --- | --- | --- |
| `GET /api/v1/export/progress.csv` | `text/csv; charset=utf-8` | `progress.csv` | Full longitudinal progress log with header row. |
| `POST /api/v1/export/anki.tsv` | `text/tab-separated-values; charset=utf-8` | `anki.tsv` | Converts a standalone JSON array of `AnkiCandidate` objects into UTF-8 Anki **Basic** HTML TSV with `#separator:tab`, `#html:true`, and `#notetype:Basic` directives and 2 columns (`Front`, `Back`). |
| `GET /api/v1/export/sessions/{session_id}/anki.tsv` | `text/tab-separated-values; charset=utf-8` | `<session_id>-anki.tsv` | Exports a session's `anki_candidates` as UTF-8 Anki **Basic** HTML TSV with `#separator:tab`, `#html:true`, and `#notetype:Basic` directives and 2 columns (`Front`, `Back`). |
| `GET /api/v1/export/sessions/{session_id}/bundle.zip` | `application/zip` | `<session_id>.zip` | ZIP archive containing `<session_id>/content.json`, plus `<session_id>/notes.md` and `<session_id>/audio.<ext>` when present. |
