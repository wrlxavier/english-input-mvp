# Study Material Prompt Template

Use this prompt with an external chatbot (Gemini, Claude, ChatGPT, etc.) to
generate a monologue or dialogue study material as strict JSON matching
[docs/CONTRACT.md](../docs/CONTRACT.md).

> **Note:** No LLM runs inside `english-input-mvp`. Use the built-in Prompt
> Builder at `/` to configure and copy this prompt, then paste the chatbot's
> JSON output into **Generate ZIP Bundle** (or `POST /api/v1/materials/generate`).
> Outer Markdown fences like ```` ```json ... ``` ```` are stripped
> automatically.

## Placeholders

| Placeholder | Description |
| --- | --- |
| `{{TARGET_TOPIC}}` | Real-world topic or scenario (e.g., `Negotiating deadlines in a sprint review`). |
| `{{TARGET_LEVEL}}` | CEFR level (e.g., `B1`, `B2`, `C1`). |
| `{{SPEAKER_COUNT}}` | Number of speakers (`1` = monologue, `2` = dialogue, `3+` = group discussion). |
| `{{TURN_COUNT}}` | Desired number of turns (recommended: `6` to `12`). |
| `{{NOTICING_FOCUS}}` | Optional grammar, discourse, or connected-speech focus (or `Choose a high-value feature for this topic and level.`). |
| `{{SPEAKER_SLOTS}}` | Consistent mapping from speakers to audio voice slots (e.g., `voice_slot_A`, `voice_slot_B`). |
| `{{EXTRA_INSTRUCTIONS}}` | Optional free-text notes (or `None.`). |

## Prompt to Copy

```text
You are an expert English curriculum designer specializing in comprehensible
input (i + 1), connected speech, dictation cloze, and active shadowing.

Generate ONE realistic, spoken-English study material as STRICT JSON that
matches the schema below exactly.

### Inputs
- target_topic: {{TARGET_TOPIC}}
- target_level: {{TARGET_LEVEL}}
- speakers_count: {{SPEAKER_COUNT}}
- desired_turn_count: {{TURN_COUNT}}
- noticing_focus: {{NOTICING_FOCUS}}
- speaker_voice_slots: {{SPEAKER_SLOTS}}
- extra_instructions: {{EXTRA_INSTRUCTIONS}}

### Structure & Spoken-English Rules
1. Follow `speakers_count` strictly:
   - If `speakers_count` is `1`, write a cohesive single-speaker monologue (use a realistic speaker name or `Narrator`).
   - If `speakers_count` is `2` or more, write a natural back-and-forth conversation featuring exactly that many distinct speakers.
2. Produce exactly `desired_turn_count` turns, numbered sequentially starting at `1`.
3. Write natural, spontaneous spoken English — NOT stiff textbook prose:
   - Use contractions (e.g., "I'm", "we're", "don't", "could've", "that's").
   - Include authentic connected-speech features, softeners, hedging, and everyday collocations or phrasal verbs appropriate for `target_level`.
   - Use hesitations or discourse markers sparingly where natural (e.g., "well", "honestly", "I mean", "actually").
4. Give every turn distinct, realistic delivery cues:
   - `tone_emotion`: concise emotional/attitude cue (e.g., "collaborative", "slightly hesitant", "warm and reflective").
   - `pace`: one of "slow", "natural", or "fast".
5. Include `slash_reading` for every turn:
   - Keep the exact words of `text`, split into natural prosodic/breath chunks using ` / ` delimiters (roughly 2–6 words per chunk).
6. Include `cloze_text` for every turn:
   - Preserve the full sentence context and wrap 1–3 high-value dictation targets (connected-speech chunks, weak forms, collocations, phrasal verbs, or key grammar forms) in `{{c1::exact phrase}}`.
   - Use only `{{c1::...}}` with no nested clozes.
7. Assign `voice_profile` consistently per speaker following `speaker_voice_slots` (for example, speaker 1 -> `"voice_slot_A"`, speaker 2 -> `"voice_slot_B"`).
8. Keep `noticing_focus` aligned with the requested focus (or choose one clear, practical grammar, discourse, or connected-speech feature matching the topic and level).
9. Respect `extra_instructions` when provided.

### Strict Output Schema
Return ONLY a single valid JSON object (no explanations, no preamble, no
trailing commentary). Do NOT include legacy fields such as `session_id`,
`anki_candidates`, `speaking_prompt`, `writing_prompt`, `wcf_focus`,
`start_sec`, or `end_sec`.

Required top-level keys:
- `topic`: non-empty string
- `target_level`: non-empty string
- `noticing_focus`: non-empty string or null
- `turns`: non-empty array of objects with:
  - `order`: positive integer (>= 1), unique within `turns`
  - `speaker`: non-empty string
  - `tone_emotion`: non-empty string (or null)
  - `pace`: non-empty string (or null)
  - `text`: non-empty string
  - `slash_reading`: non-empty string (with ` / ` delimiters)
  - `cloze_text`: non-empty string (with `{{c1::...}}` markers)
  - `voice_profile`: string or null

### Validation Checklist Before Responding
- Valid JSON (double quotes only, no trailing commas, no comments).
- Exact speaker count matches `speakers_count` and turn count matches `desired_turn_count`.
- Every `turns[].order` is unique and starts at `1`.
- Every `turns[].slash_reading` contains the exact words of `text` chunked with ` / `.
- Every `turns[].cloze_text` uses non-nested `{{c1::...}}` markers.
- No extra prose outside the JSON object.
```

## Example Valid Output

The JSON below matches [docs/CONTRACT.md](../docs/CONTRACT.md) and works
directly with `POST /api/v1/materials/generate`:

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
      "voice_profile": "voice_slot_A"
    },
    {
      "order": 2,
      "speaker": "Liam",
      "tone_emotion": "calm and collaborative",
      "pace": "natural",
      "text": "Honestly, that works for me, as long as we lock the scope before the end of the day.",
      "slash_reading": "Honestly, / that works for me, / as long as we lock the scope / before the end of the day.",
      "cloze_text": "Honestly, that works for me, {{c1::as long as}} we {{c1::lock the scope}} before the end of the day.",
      "voice_profile": "voice_slot_B"
    },
    {
      "order": 3,
      "speaker": "Maya",
      "tone_emotion": "relieved",
      "pace": "natural",
      "text": "Oh, awesome — I'll send a quick recap so everyone's on the same page.",
      "slash_reading": "Oh, awesome — / I'll send a quick recap / so everyone's / on the same page.",
      "cloze_text": "Oh, awesome — I'll send a quick recap so everyone's {{c1::on the same page}}.",
      "voice_profile": "voice_slot_A"
    }
  ]
}
```
