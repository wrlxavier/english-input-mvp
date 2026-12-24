# Anki Contextual Flashcards Prompt Template

Use this prompt with an external chatbot (Gemini, Claude, ChatGPT, etc.) to
turn a short list of target words, idioms, or grammatical structures into
low-friction, high-retention, monolingual contextual flashcards matching the
`AnkiCandidate` schema in [docs/CONTRACT.md](../docs/CONTRACT.md).

> **Note:** `english-input-mvp` has no built-in SRS scheduler. Paste the
> generated JSON array directly into `POST /api/v1/export/anki.tsv` (or include
> matching `anki_candidates` in a weekly session JSON for automatic per-session
> export via `GET /api/v1/export/sessions/{session_id}/anki.tsv`) to download an
> Anki-ready **Basic** HTML TSV file.

## How to Use

1. Gather 3–10 target words, idioms, or grammatical structures noticed during
   reading, listening, or free recall (for example from `listening_gaps` or
   `structures_seen` in `progress.csv`).
2. Copy the prompt inside the block below (or use `/prompts` in the web UI).
3. Replace every `{{PLACEHOLDER}}`:
   - `{{TARGET_LEVEL}}` — CEFR level (e.g., `B1`, `B2`, `C1`).
   - `{{CONTEXT_TOPIC}}` — domain or conversation context (e.g., `Remote engineering standups`).
   - `{{TARGET_CHUNKS}}` — bullet list of words, idioms, or structures to turn into cards.

## Prompt to Copy

```text
You are an expert English lexicographer, phonetics specialist, and Anki card designer.

Convert the target words, idioms, and grammatical structures below into low-friction, high-retention, monolingual contextual flashcards as STRICT JSON.

### Inputs
- target_level: {{TARGET_LEVEL}}
- context_topic: {{CONTEXT_TOPIC}}
- target_chunks:
{{TARGET_CHUNKS}}

### Card Design Rules
1. MONOLINGUAL ONLY: Every field must be written exclusively in English. NEVER include Portuguese or any L1 translations, and NEVER generate isolated word-definition pairs without a full sentence.
2. FRONT (`front_sentence`):
   - Write a complete, natural spoken or everyday English sentence calibrated to `target_level` and grounded in `context_topic`.
   - Highlight the exact target word, phrase, or grammatical structure (including required prepositions or collocates) using HTML bold tags: `<b>...</b>`.
   - NEVER use Anki cloze syntax (`{{c1::...}}`).
   - Keep only ONE bolded target chunk per card so comprehension focus stays sharp and unambiguous.
   - Use natural contractions and realistic phrasing where appropriate.
3. TARGET CHUNK (`target_chunk`):
   - Must exactly match the plain text inside `<b>...</b>` (trim outer punctuation).
4. PRONUNCIATION (`pronunciation_ipa`):
   - Provide the standard General American IPA transcription of `target_chunk` enclosed in slashes (e.g., `/æz lɔːŋ æz/`), wrapped in HTML bold tags: `<b>/.../</b>`.
   - For multi-word expressions, reflect natural spoken pronunciation (including stress marks `ˈ` where helpful).
5. SYNONYMS (`synonyms`):
   - Provide 1 to 3 natural English synonyms or close functional equivalents that fit the same context (e.g., `"provided that, on the condition that"`).
   - If the structure has no clean direct synonym, return an empty string `""` and rely on `usage_explanation`.
6. USAGE EXPLANATION (`usage_explanation`):
   - Write a concise, clear English explanation (1 to 2 short sentences max) describing the *effect, communicative purpose, and usage* of the bolded expression in that exact sentence (optionally noting register, e.g., informal/professional).
   - Avoid stiff dictionary dumps; focus on *how* the structure shapes the meaning of the sentence.
7. CARD COUNT:
   - Produce one card per target chunk unless a chunk has two genuinely distinct meanings or grammatical functions worth contrasting (maximum 2 cards for the same chunk).
8. TSV SAFETY:
   - Never include tab characters (`\t`) or literal line breaks (`\n`) inside any string value (cards export to `anki.tsv`).

### Strict Output Schema
Return ONLY a valid JSON array of objects (no explanations, no preamble, no trailing notes):

- `front_sentence`: non-empty string containing the full sentence with the target chunk wrapped in `<b>...</b>`
- `target_chunk`: non-empty string matching the text inside `<b>...</b>`
- `pronunciation_ipa`: non-empty string in `<b>/.../</b>` format (General American IPA)
- `synonyms`: string with comma-separated contextual equivalents in English (or `""` if none apply directly)
- `usage_explanation`: non-empty string (brief English explanation of function, purpose, and nuance in that sentence)

### Validation Checklist Before Responding
- Valid JSON array (double quotes only, no trailing commas, no comments).
- Zero translations and zero cloze markers (`{{c1::...}}`).
- Every `front_sentence` wraps the exact target expression cleanly in `<b>...</b>`.
- Every `pronunciation_ipa` uses accurate IPA wrapped in `<b>/.../</b>`.
- No `\t` or raw `\n` characters inside any string value.
- No extra text outside the JSON array.
```

## Example Valid Output

Submit this JSON array directly to `POST /api/v1/export/anki.tsv` (matching
[docs/CONTRACT.md](../docs/CONTRACT.md)):

```json
[
  {
    "front_sentence": "We're still waiting on QA, so let's <b>hold off on</b> shipping the update until tomorrow morning.",
    "target_chunk": "hold off on",
    "pronunciation_ipa": "<b>/hoʊld ˈɔːf ɑːn/</b>",
    "synonyms": "delay, postpone, wait on",
    "usage_explanation": "Signals a deliberate, temporary pause before taking action, common in everyday workplace conversations."
  },
  {
    "front_sentence": "I didn't mean to talk over you — <b>go right ahead</b> with your point.",
    "target_chunk": "go right ahead",
    "pronunciation_ipa": "<b>/ɡoʊ raɪt əˈhɛd/</b>",
    "synonyms": "please continue, feel free to proceed",
    "usage_explanation": "Polite, natural encouragement inviting someone to keep speaking or act without hesitation."
  },
  {
    "front_sentence": "Honestly, that works for me, <b>as long as</b> we lock the scope before the end of the day.",
    "target_chunk": "as long as",
    "pronunciation_ipa": "<b>/æz lɔːŋ æz/</b>",
    "synonyms": "",
    "usage_explanation": "Sets a clear practical condition for agreement in a softer, more conversational tone than 'only if'."
  }
]
```

### Converting to `anki.tsv`

Export the ready-to-import Anki file directly from either endpoint:

```text
POST /api/v1/export/anki.tsv
GET  /api/v1/export/sessions/{session_id}/anki.tsv
```

Each file starts with Anki import directives (`#separator:tab`, `#html:true`,
`#notetype:Basic`) followed by two tab-separated columns (`Front<TAB>Back`):

- `Front`: `{front_sentence}`
- `Back` (with `synonyms`): `{pronunciation_ipa}<br><br><i>Synonyms:</i> {synonyms}<br><br>{usage_explanation}`
- `Back` (without `synonyms`): `{pronunciation_ipa}<br><br>{usage_explanation}`
