# Anki Cloze Cards Prompt Template

Use this prompt with an external chatbot (Gemini, Claude, ChatGPT, etc.) to
turn a short list of target words, phrasal verbs, or chunks into contextual
cloze cards matching the `anki_candidates` schema in
[docs/CONTRACT.md](../docs/CONTRACT.md).

> **Note:** `english-input-mvp` has no built-in SRS scheduler. Either merge the
> generated `anki_candidates` array into a session JSON before importing via
> `POST /api/v1/sessions` (then export `anki.tsv`), or import the resulting
> contextual cards directly into Anki.

## How to Use

1. Gather 3–10 target words or chunks noticed during reading, listening, or
   free recall (for example from `listening_gaps` or `structures_seen` in
   `progress.csv`).
2. Copy the prompt inside the block below.
3. Replace every `{{PLACEHOLDER}}`:
   - `{{TARGET_LEVEL}}` — CEFR level (e.g., `B1`, `B2`, `C1`).
   - `{{CONTEXT_TOPIC}}` — domain or conversation context (e.g., `Remote engineering standups`).
   - `{{TARGET_CHUNKS}}` — bullet list of expressions/words to turn into cards.
   - `{{OPTIONAL_DIALOGUE_TURNS}}` — optional numbered turns (`order: text`) if linking `audio_turn_order` to an existing session; otherwise write `None`.

## Prompt to Copy

```text
You are an expert English lexicographer and Anki card designer.

Convert the target words and chunks below into high-retention, contextual cloze
flashcards as STRICT JSON matching the `anki_candidates` schema.

### Inputs
- target_level: {{TARGET_LEVEL}}
- context_topic: {{CONTEXT_TOPIC}}
- target_chunks:
{{TARGET_CHUNKS}}
- optional_dialogue_turns (only for matching `audio_turn_order`):
{{OPTIONAL_DIALOGUE_TURNS}}

### Card Design Rules
1. NEVER generate isolated words or word-for-word translation pairs.
   - Bad: `"postpone" -> "adiar"`
   - Good: `"Could we {{c1::push the demo back}} to Friday?"` with
     `contextual_meaning`: `"reschedule something to a later date or time"`.
2. Every `cloze_sentence` must be a complete, natural spoken or everyday
   sentence in English calibrated to `{{TARGET_LEVEL}}` and grounded in
   `{{CONTEXT_TOPIC}}`.
3. Wrap the exact target expression (including required prepositions or
   collocates) inside a single Anki cloze marker: `{{c1::...}}`.
   - Use only `{{c1::...}}` (no nested clozes, no `c2`/`c3`).
   - Keep one target chunk per card so recall stays sharp and unambiguous.
4. Use natural contractions and realistic phrasing where appropriate.
5. `target_chunk` must exactly match the text inside `{{c1::...}}` (trim outer
   punctuation).
6. `contextual_meaning` must be a short, clear English paraphrase describing
   what the chunk means *in that exact sentence* (optionally noting register,
   e.g., informal/professional). Avoid bare dictionary dumps and never include
   tab characters (`\t`).
7. `audio_turn_order`:
   - If `optional_dialogue_turns` is provided and the card comes from or maps
     directly to a specific turn, set `audio_turn_order` to that turn's
     positive integer `order`.
   - Otherwise, set `audio_turn_order` to `null`.
8. Produce one card per target chunk unless a chunk has two genuinely distinct
   meanings worth contrasting (maximum 2 cards for the same chunk).

### Strict Output Schema
Return ONLY a valid JSON array of objects (no explanations, no preamble, no
trailing notes):

- `cloze_sentence`: non-empty string containing `{{c1::...}}`
- `target_chunk`: non-empty string matching the cloze deletion
- `contextual_meaning`: non-empty string (English contextual paraphrase)
- `audio_turn_order`: positive integer matching a provided turn `order`, or `null`

### Validation Checklist Before Responding
- Valid JSON array (double quotes only, no trailing commas, no comments).
- Zero isolated translation cards — every card is a full contextual sentence.
- Every `cloze_sentence` uses `{{c1::...}}` cleanly.
- No tab characters inside any string value (cards export to `anki.tsv`).
- `audio_turn_order` is `null` unless `optional_dialogue_turns` supplied that exact integer.
- No extra text outside the JSON array.
```

## Example Valid Output

Place this array under `"anki_candidates"` inside a session JSON imported via
`POST /api/v1/sessions` (matching [docs/CONTRACT.md](../docs/CONTRACT.md)):

```json
[
  {
    "cloze_sentence": "We're still waiting on QA, so let's {{c1::hold off on}} shipping the update until tomorrow morning.",
    "target_chunk": "hold off on",
    "contextual_meaning": "deliberately delay doing something for a short time (informal/workplace)",
    "audio_turn_order": null
  },
  {
    "cloze_sentence": "I didn't mean to talk over you — {{c1::go right ahead}} with your point.",
    "target_chunk": "go right ahead",
    "contextual_meaning": "polite encouragement inviting someone to continue speaking or acting",
    "audio_turn_order": null
  },
  {
    "cloze_sentence": "Let's wrap up early today and {{c1::circle back to}} the pricing question on Monday.",
    "target_chunk": "circle back to",
    "contextual_meaning": "return to discuss an earlier topic later (workplace idiom)",
    "audio_turn_order": null
  }
]
```

### Converting to `anki.tsv`

When imported as part of a session via `POST /api/v1/sessions`, export the
ready-to-import Anki file directly from:

```text
GET /api/v1/export/sessions/<session_id>/anki.tsv
```

Each line is headerless UTF-8 TSV with four columns:
`cloze_sentence<TAB>target_chunk<TAB>contextual_meaning<TAB>tags`.
