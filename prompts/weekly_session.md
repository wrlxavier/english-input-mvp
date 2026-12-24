# Weekly Session Prompt Template

Use this prompt with an external chatbot (Gemini, Claude, ChatGPT, etc.) to
generate a single active-study dialogue session as strict JSON matching
[docs/CONTRACT.md](../docs/CONTRACT.md).

> **Note:** No LLM runs inside `english-input-mvp`. Paste the chatbot's output
> directly into **Import New Material** (`/import`) or `POST /api/v1/sessions`
> (outer Markdown fences like ```` ```json ... ``` ```` are stripped
> automatically).

## How to Use

1. Export or open your latest rows from `study_data/progress.csv` (for example
   via `GET /api/v1/export/progress.csv` or the **Export Progress CSV** button).
2. Copy the prompt inside the block below.
3. Replace every `{{PLACEHOLDER}}` with your values:
   - `{{TARGET_TOPIC}}` — real-world topic or scenario (e.g., `Negotiating deadlines in a sprint review`).
   - `{{TARGET_LEVEL}}` — CEFR level (e.g., `B1`, `B2`, `C1`).
   - `{{TURN_COUNT}}` — number of dialogue turns (recommended: `6` to `10`).
   - `{{PROGRESS_CSV_ROWS}}` — header + last 3–10 rows of `progress.csv` (or write `None yet — first session.` if starting fresh).
4. Paste the resulting JSON into `/import` (and optionally attach audio or
   generate it later with `scripts/generate_audio.py`).

## Prompt to Copy

```text
You are an expert English curriculum designer specializing in comprehensible
input (i + 1), connected speech, and active shadowing practice.

Generate ONE realistic, spoken-English study session as STRICT JSON that matches
the schema below exactly.

### Inputs
- target_topic: {{TARGET_TOPIC}}
- target_level: {{TARGET_LEVEL}}
- desired_turn_count: {{TURN_COUNT}}
- recent_progress_csv:
{{PROGRESS_CSV_ROWS}}

### Adaptation Rules (i + 1)
1. Carefully inspect `recent_progress_csv`:
   - Re-expose patterns from `listening_gaps`, `speaking_errors`, and
     `writing_errors` naturally inside the dialogue without making it sound
     like a grammar drill.
   - Build gently above the learner's current level (`i + 1`), keeping roughly
     85–90% immediately comprehensible and 10–15% challenging collocations or
     structures.
   - Align `wcf_focus` with the highest-leverage recurring friction point (or
     a core feature of the target topic if no rows are provided).
   - Calibrate pace cues and sentence length to recent `shadowing_pct` scores
     (shorter, clearer turns if recent scores are below 70%; denser turns and
     faster exchanges if above 85%).
   - Honor any preferences or difficulties mentioned in `notes`.

### Spoken-English & Connected-Speech Rules
1. Write natural, spontaneous dialogue — NOT textbook prose.
2. Include authentic features of spoken English across the turns:
   - Contractions (e.g., "I'm", "we're", "don't", "could've", "that's", "we'll").
   - Natural hesitations and discourse fillers where realistic (e.g., "uh",
     "um", "well", "I mean", "you know", "honestly", "actually", false starts).
   - Hedging, softeners, backchanneling, and everyday collocations/phrasal verbs.
3. Give every turn distinct, realistic delivery cues:
   - `tone_emotion`: short emotional/attitude cue (e.g., "collaborative",
     "slightly hesitant", "reassuring", "mildly frustrated", "enthusiastic").
   - `pace`: one of "slow", "natural", or "fast" (or a clear brief cue).
4. Include `slash_reading` for every turn:
   - Keep the exact words of `text`, split into natural prosodic/breath chunks
     using ` / ` delimiters (roughly 2–6 words per chunk).
5. Include `cloze_text` for every turn:
   - Keep the sentence meaningful and wrap 1–3 high-value dictation targets
     (connected-speech chunks, weak forms, collocations, phrasal verbs, or key
     grammar forms) in Anki cloze syntax: `{{c1::exact phrase}}`.
   - Use only `{{c1::...}}` (no nested clozes).
6. Assign `voice_profile` consistently per speaker (e.g., speaker 1 ->
   "voice_slot_A", speaker 2 -> "voice_slot_B") so the optional ElevenLabs CLI
   can map speakers cleanly.
7. Set `start_sec` and `end_sec` to `null` (or omit them).
8. Include 3–6 `anki_candidates` following the exact monolingual contextual flashcard rules below:
   - MONOLINGUAL ONLY: Every field must be written exclusively in English. NEVER include Portuguese or any L1 translations, and NEVER generate isolated word-definition pairs without a full sentence.
   - `front_sentence`: complete, natural spoken or everyday English sentence with the exact target chunk wrapped in ONE `<b>...</b>` tag (NEVER use Anki cloze syntax `{{c1::...}}`).
   - `target_chunk`: must exactly match the plain text inside `<b>...</b>` (trim outer punctuation).
   - `pronunciation_ipa`: standard General American IPA transcription of `target_chunk` enclosed in slashes and wrapped in HTML bold tags: `<b>/.../</b>`.
   - `synonyms`: 1 to 3 natural English synonyms or close functional equivalents fitting the context, or `""` if no clean direct synonym applies.
   - `usage_explanation`: concise English explanation (1 to 2 short sentences max) describing the *effect, communicative purpose, and usage* of the bolded expression in that sentence (never a stiff dictionary dump).
   - `audio_turn_order`: integer `order` of the dialogue turn where the chunk appears (or `null` if it is a closely related contextual variant).
   - TSV SAFETY: Never include tab characters (`\t`) or literal line breaks (`\n`) inside any string value (cards export to `anki.tsv`).
9. Include actionable production prompts:
   - `speaking_prompt`: a concrete 60–90 second spoken task tied to the topic.
   - `writing_prompt`: a concise 3–5 sentence written task tied to the topic.
   - `noticing_focus`: one clear grammar, discourse, or connected-speech
     feature to look for during active reading.
   - `wcf_focus`: the specific Written Corrective Feedback target for review.

### Strict Output Schema
Return ONLY a single valid JSON object (no explanations, no preamble, no
trailing notes). Do NOT include `session_id`, `has_audio`, or `created_at` (the
server assigns those automatically on import).

Required top-level keys:
- `topic`: non-empty string
- `target_level`: non-empty string
- `noticing_focus`: non-empty string
- `turns`: non-empty array of objects with:
  - `order`: positive integer (>= 1), unique within `turns`
  - `speaker`: non-empty string
  - `tone_emotion`: non-empty string
  - `pace`: non-empty string
  - `text`: non-empty string
  - `slash_reading`: non-empty string (with `/` delimiters)
  - `cloze_text`: non-empty string (with `{{c1::...}}` syntax)
  - `voice_profile`: string or null
  - `start_sec`: null (or finite number >= 0)
  - `end_sec`: null (or finite number >= start_sec)
- `speaking_prompt`: non-empty string
- `writing_prompt`: non-empty string
- `wcf_focus`: non-empty string
- `anki_candidates`: array of objects with:
  - `front_sentence`: non-empty string containing the full sentence with ONE `<b>...</b>` highlight (zero cloze markers)
  - `target_chunk`: non-empty string matching the text inside `<b>...</b>`
  - `pronunciation_ipa`: non-empty string in `<b>/.../</b>` format (General American IPA)
  - `synonyms`: string with comma-separated English equivalents (or `""` if none apply directly)
  - `usage_explanation`: non-empty string (brief English explanation of function, purpose, and nuance)
  - `audio_turn_order`: positive integer matching an existing `turns[].order`, or null

### Validation Checklist Before Responding
- Valid JSON (double quotes only, no trailing commas, no comments).
- Every `turns[].order` is unique and starts at `1`.
- Every `anki_candidates[].front_sentence` uses a single `<b>...</b>` tag and zero cloze markers (`{{c1::...}}`).
- Every `anki_candidates[].pronunciation_ipa` uses `<b>/.../</b>` format.
- Every `anki_candidates[].audio_turn_order` is either `null` or matches an existing `turns[].order`.
- No `\t` or raw `\n` characters inside any `anki_candidates` string value.
- Dialogue sounds natural out loud with contractions, hesitations, and varied tone cues.
- No extra text outside the JSON object.
```

## Example Valid Output

The JSON below matches [docs/CONTRACT.md](../docs/CONTRACT.md) and imports
directly into `POST /api/v1/sessions`:

```json
{
  "topic": "Negotiating deadlines in a sprint review",
  "target_level": "B2",
  "noticing_focus": "Hedging expressions, softeners, and conditional boundary setting",
  "turns": [
    {
      "order": 1,
      "speaker": "Maya",
      "tone_emotion": "slightly hesitant",
      "pace": "natural",
      "text": "Hey, um, could we push the demo back to Friday? I mean, we're close, we just need a bit more time to polish the onboarding flow.",
      "slash_reading": "Hey, um, / could we push / the demo back to Friday? / I mean, we're close, / we just need a bit more time / to polish the onboarding flow.",
      "cloze_text": "Hey, um, could we {{c1::push the demo back}} to Friday? I mean, we're close, we just need {{c1::a bit more time}} to polish the onboarding flow.",
      "voice_profile": "voice_slot_A",
      "start_sec": null,
      "end_sec": null
    },
    {
      "order": 2,
      "speaker": "Liam",
      "tone_emotion": "calm and collaborative",
      "pace": "natural",
      "text": "Honestly, that works for me, as long as we lock the scope before the end of the day.",
      "slash_reading": "Honestly, / that works for me, / as long as we lock the scope / before the end of the day.",
      "cloze_text": "Honestly, that works for me, {{c1::as long as}} we {{c1::lock the scope}} before the end of the day.",
      "voice_profile": "voice_slot_B",
      "start_sec": null,
      "end_sec": null
    },
    {
      "order": 3,
      "speaker": "Maya",
      "tone_emotion": "relieved",
      "pace": "natural",
      "text": "Oh, awesome — I'll send a quick recap so everyone's on the same page.",
      "slash_reading": "Oh, awesome — / I'll send a quick recap / so everyone's / on the same page.",
      "cloze_text": "Oh, awesome — I'll send a quick recap so everyone's {{c1::on the same page}}.",
      "voice_profile": "voice_slot_A",
      "start_sec": null,
      "end_sec": null
    }
  ],
  "speaking_prompt": "Ask your team lead for a two-day extension on a deliverable using at least two hedging phrases and one conditional commitment.",
  "writing_prompt": "Write a 4-sentence Slack update confirming the new Friday demo deadline, explaining the polish needed, and locking the scope for today.",
  "wcf_focus": "Hedging modals and first conditional boundaries (as long as / unless)",
  "anki_candidates": [
    {
      "front_sentence": "Hey, um, could we <b>push the demo back</b> to Friday so we have time to polish the flow?",
      "target_chunk": "push the demo back",
      "pronunciation_ipa": "<b>/pʊʃ ðə ˈdɛmoʊ bæk/</b>",
      "synonyms": "delay the demo, reschedule the demo",
      "usage_explanation": "Soft, conversational way to ask to move a planned event to a later date or time.",
      "audio_turn_order": 1
    },
    {
      "front_sentence": "Honestly, that works for me, <b>as long as</b> we lock the scope before the end of the day.",
      "target_chunk": "as long as",
      "pronunciation_ipa": "<b>/æz lɔːŋ æz/</b>",
      "synonyms": "",
      "usage_explanation": "Sets a clear practical condition for agreement in a softer, more natural tone than 'only if'.",
      "audio_turn_order": 2
    },
    {
      "front_sentence": "I'll send a quick recap so everyone's <b>on the same page</b>.",
      "target_chunk": "on the same page",
      "pronunciation_ipa": "<b>/ɑːn ðə seɪm peɪdʒ/</b>",
      "synonyms": "aligned, in agreement",
      "usage_explanation": "Workplace idiom meaning everyone shares the same understanding of the plan or decision.",
      "audio_turn_order": 3
    }
  ]
}
```
