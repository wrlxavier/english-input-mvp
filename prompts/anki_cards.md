# Anki Cloze Cards Prompt Template

Use this prompt with an external chatbot (Gemini, Claude, ChatGPT, etc.) to
turn a short list of target words, phrasal verbs, or chunks into standalone
contextual cloze cards matching the `AnkiCard` export schema in
[docs/CONTRACT.md](../docs/CONTRACT.md).

> **Note:** `english-input-mvp` has no built-in SRS scheduler and keeps Anki
> cards completely separate from study sessions (`content.json`). Send the
> generated JSON array directly to `POST /api/v1/export/anki.tsv` to download
> an Anki-ready TSV file, or import the cards into Anki directly.

## How to Use

1. Gather 3–10 target words or chunks noticed during reading, listening, or
   free recall (for example from `listening_gaps` or `structures_seen` in
   `progress.csv`).
2. Copy the prompt inside the block below.
3. Replace every `{{PLACEHOLDER}}`:
   - `{{TARGET_LEVEL}}` — CEFR level (e.g., `B1`, `B2`, `C1`).
   - `{{CONTEXT_TOPIC}}` — domain or conversation context (e.g., `Remote engineering standups`).
   - `{{TARGET_CHUNKS}}` — bullet list of expressions/words to turn into cards.

## Prompt to Copy

```text
You are an expert English lexicographer and Anki card designer.

Convert the target words and chunks below into high-retention, standalone
contextual cloze flashcards as STRICT JSON.

### Inputs
- target_level: {{TARGET_LEVEL}}
- context_topic: {{CONTEXT_TOPIC}}
- target_chunks:
{{TARGET_CHUNKS}}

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
7. Produce one card per target chunk unless a chunk has two genuinely distinct
   meanings worth contrasting (maximum 2 cards for the same chunk).

### Strict Output Schema
Return ONLY a valid JSON array of objects (no explanations, no preamble, no
trailing notes):

- `cloze_sentence`: non-empty string containing `{{c1::...}}`
- `target_chunk`: non-empty string matching the cloze deletion
- `contextual_meaning`: non-empty string (English contextual paraphrase)

### Validation Checklist Before Responding
- Valid JSON array (double quotes only, no trailing commas, no comments).
- Zero isolated translation cards — every card is a full contextual sentence.
- Every `cloze_sentence` uses `{{c1::...}}` cleanly.
- No tab characters inside any string value (cards export to `anki.tsv`).
- No extra text outside the JSON array.
```

## Example Valid Output

Submit this JSON array directly to `POST /api/v1/export/anki.tsv` (matching
[docs/CONTRACT.md](../docs/CONTRACT.md)):

```json
[
  {
    "cloze_sentence": "We're still waiting on QA, so let's {{c1::hold off on}} shipping the update until tomorrow morning.",
    "target_chunk": "hold off on",
    "contextual_meaning": "deliberately delay doing something for a short time (informal/workplace)"
  },
  {
    "cloze_sentence": "I didn't mean to talk over you — {{c1::go right ahead}} with your point.",
    "target_chunk": "go right ahead",
    "contextual_meaning": "polite encouragement inviting someone to continue speaking or acting"
  },
  {
    "cloze_sentence": "Let's wrap up early today and {{c1::circle back to}} the pricing question on Monday.",
    "target_chunk": "circle back to",
    "contextual_meaning": "return to discuss an earlier topic later (workplace idiom)"
  }
]
```

### Converting to `anki.tsv`

Export the ready-to-import Anki file directly from the standalone endpoint:

```text
POST /api/v1/export/anki.tsv
```

Each line is headerless UTF-8 TSV with three columns:
`cloze_sentence<TAB>target_chunk<TAB>contextual_meaning`.
