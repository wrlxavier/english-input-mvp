# Study Material Prompt Template

Use this prompt with an external chatbot (Gemini, Claude, ChatGPT, etc.) to
generate a monologue or dialogue study material as strict JSON matching
[docs/CONTRACT.md](../docs/CONTRACT.md).

> **Note:** No LLM runs inside `english-input-mvp`. Use the built-in Prompt
> Builder at `/` to configure and copy this prompt, then paste the chatbot's
> JSON output into **Generate ZIP Bundle** (or `POST /api/v1/materials/generate`).
> Outer Markdown fences like ```` ```json ... ``` ```` are stripped
> automatically.

## Voice Slots

Four fixed voice profiles are available for ElevenLabs synthesis. The user only
chooses the number of speakers (`1` to `4`); the external AI selects the best
matching distinct slot(s) for the topic and characters:

| Slot | Profile |
| --- | --- |
| `voice_slot_A` | Male, young adult (20–30 years old) |
| `voice_slot_B` | Female, young adult (20–30 years old) |
| `voice_slot_C` | Male, mature adult (40s–50s+) |
| `voice_slot_D` | Female, mature adult (40s–50s+) |

## Placeholders

| Placeholder | Description |
| --- | --- |
| `{{TARGET_TOPIC}}` | Real-world topic or scenario (e.g., `Negotiating deadlines in a sprint review`). |
| `{{TARGET_LEVEL}}` | CEFR level (e.g., `B1`, `B2`, `C1`). |
| `{{SPEAKER_COUNT}}` | Number of speakers (`1` to `4`; `1` = monologue, `2` = dialogue, `3` = trio, `4` = group). |
| `{{TURN_COUNT}}` | Desired number of turns (recommended: `6` to `12`). |
| `{{NOTICING_FOCUS}}` | Optional grammar, discourse, or connected-speech focus (or `Choose a high-value feature for this topic and level.`). |
| `{{SPEAKER_SLOTS}}` | Available voice catalog (`voice_slot_A`–`voice_slot_D`) and casting instruction for the selected speaker count. |
| `{{AUDIO_DIRECTION}}` | ElevenLabs inline Audio Tags rules for `tts_text` (enabled by default in the Prompt Builder, or disabled to emit plain tagless speech). |
| `{{HISTORY_GUIDANCE}}` | Optional *i + 1* exposure-history instruction block (empty when disabled in the Prompt Builder). |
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
- expressive_audio_direction:
{{AUDIO_DIRECTION}}
- extra_instructions: {{EXTRA_INSTRUCTIONS}}

### Structure & Spoken-English Rules
1. Follow `speakers_count` strictly (`1` to `4` speakers):
   - If `speakers_count` is `1`, write a cohesive single-speaker monologue (use a realistic speaker name or `Narrator`).
   - If `speakers_count` is `2`, `3`, or `4`, write a natural conversation featuring exactly that many distinct speakers.
2. Produce exactly `desired_turn_count` turns, numbered sequentially starting at `1`.
3. Cast voices thoughtfully from the four fixed voice slots ONLY:
   - `voice_slot_A`: male, young adult (aged 20–30)
   - `voice_slot_B`: female, young adult (aged 20–30)
   - `voice_slot_C`: male, mature adult (older, seasoned voice — e.g., 40s–50s+)
   - `voice_slot_D`: female, mature adult (older, seasoned voice — e.g., 40s–50s+)
   Select exactly `speakers_count` distinct slots that best fit the topic, roles, and character ages/genders (for example, a young colleague vs. a senior mentor). Keep each speaker's name, gender, and age persona consistent with their assigned `voice_profile` across every turn. Never invent slots outside `voice_slot_A`, `voice_slot_B`, `voice_slot_C`, and `voice_slot_D`.
4. Write natural, spontaneous spoken English — NOT stiff textbook prose:
   - Use contractions (e.g., "I'm", "we're", "don't", "could've", "that's").
   - Include authentic connected-speech features, softeners, hedging, and everyday collocations or phrasal verbs appropriate for `target_level`.
   - Use hesitations or discourse markers sparingly where natural (e.g., "well", "honestly", "I mean", "actually").
5. Give every turn distinct, realistic delivery cues:
   - `tone_emotion`: concise emotional/attitude cue (e.g., "collaborative", "slightly hesitant", "warm and reflective").
   - `pace`: one of "slow", "natural", or "fast".
6. Include `slash_reading` for every turn:
   - Keep the exact words of `text`, split into natural prosodic/breath chunks using ` / ` delimiters (roughly 2–6 words per chunk).
7. Include `cloze_text` for every turn:
   - Preserve the full sentence context and wrap 1–3 high-value dictation targets (connected-speech chunks, weak forms, collocations, phrasal verbs, or key grammar forms) in `{{c1::exact phrase}}`.
   - Use only `{{c1::...}}` with no nested clozes.
8. Keep `noticing_focus` aligned with the requested focus (or choose one clear, practical grammar, discourse, or connected-speech feature matching the topic and level).
9. Respect `extra_instructions` when provided.

{{HISTORY_GUIDANCE}}### Strict Output Schema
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
  - `text`: non-empty clean spoken transcript (no Audio Tags, no SSML)
  - `tts_text`: optional string (or null) — same spoken words as `text`, enriched with inline ElevenLabs `[...]` Audio Tags when expressive audio is enabled
  - `slash_reading`: non-empty clean string (exact words of `text` with ` / ` delimiters, no Audio Tags)
  - `cloze_text`: non-empty clean string (exact words of `text` with `{{c1::...}}` markers, no Audio Tags)
  - `voice_profile`: one of `"voice_slot_A"`, `"voice_slot_B"`, `"voice_slot_C"`, or `"voice_slot_D"`
- `exposure_metadata` (optional object, recommended for tracking *i + 1* exposure history):
  - `keywords`: array of concise thematic keywords or subtopics
  - `tags`: array of concise category tags (e.g., `"workplace"`, `"dialogue"`, `"hedging"`)
  - `structures`: array of English grammatical, linguistic, or discourse structures used
  - `vocabulary`: array of key words, collocations, phrasal verbs, or idioms
  - `pedagogical_notes`: brief string summarizing focus and natural next-step observations (or null)

### Validation Checklist Before Responding
- Valid JSON (double quotes only, no trailing commas, no comments).
- Exact speaker count matches `speakers_count` and turn count matches `desired_turn_count`.
- Every `turns[].voice_profile` is one of `voice_slot_A`, `voice_slot_B`, `voice_slot_C`, or `voice_slot_D`, consistent per speaker, with exactly `speakers_count` distinct slots used.
- Every `turns[].order` is unique and starts at `1`.
- Every `turns[].text`, `slash_reading`, `cloze_text`, `topic`, `noticing_focus`, `speaker`, `tone_emotion`, and `pace` is strictly free of `[...]` Audio Tags and SSML markup.
- When `tts_text` is provided, removing its bracketed `[...]` cues leaves the exact spoken words of `text`, spoken words are never placed inside `[...]`, no SSML tags are used, and Audio Tags stay restrained (typically 1–2 cues per turn).
- Every `turns[].slash_reading` contains the exact words of `text` chunked with ` / `.
- Every `turns[].cloze_text` uses non-nested `{{c1::...}}` markers.
- When `exposure_metadata` is included, keep all fields concise and free of `[...]` Audio Tags and SSML markup.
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
      "tts_text": "[slightly hesitant] Hey, um... could we push the demo back to Friday? [sighs] I mean, we're close, we just need a bit more time to polish the onboarding flow.",
      "slash_reading": "Hey, um, / could we push / the demo back to Friday? / I mean, we're close, / we just need a bit more time / to polish the onboarding flow.",
      "cloze_text": "Hey, um, could we {{c1::push the demo back}} to Friday? I mean, we're close, we just need {{c1::a bit more time}} to polish the onboarding flow.",
      "voice_profile": "voice_slot_B"
    },
    {
      "order": 2,
      "speaker": "David",
      "tone_emotion": "calm and experienced",
      "pace": "natural",
      "text": "Honestly, that works for me, as long as we lock the scope before the end of the day.",
      "tts_text": "[calm, reassuring] Honestly, that works for me... as long as we lock the scope before the end of the day.",
      "slash_reading": "Honestly, / that works for me, / as long as we lock the scope / before the end of the day.",
      "cloze_text": "Honestly, that works for me, {{c1::as long as}} we {{c1::lock the scope}} before the end of the day.",
      "voice_profile": "voice_slot_C"
    },
    {
      "order": 3,
      "speaker": "Maya",
      "tone_emotion": "relieved",
      "pace": "natural",
      "text": "Oh, awesome — I'll send a quick recap so everyone's on the same page.",
      "tts_text": "[relieved, slight chuckle] Oh, awesome — I'll send a quick recap so everyone's on the same page.",
      "slash_reading": "Oh, awesome — / I'll send a quick recap / so everyone's / on the same page.",
      "cloze_text": "Oh, awesome — I'll send a quick recap so everyone's {{c1::on the same page}}.",
      "voice_profile": "voice_slot_B"
    }
  ],
  "exposure_metadata": {
    "keywords": ["deadline negotiation", "sprint review"],
    "tags": ["workplace", "dialogue", "hedging"],
    "structures": [
      "could we + base verb for polite requests",
      "as long as + present simple for conditional boundaries"
    ],
    "vocabulary": [
      "push the demo back",
      "a bit more time",
      "lock the scope",
      "on the same page"
    ],
    "pedagogical_notes": "Focused on polite hedging and conditional agreement in a low-tension team check-in."
  }
}
```
