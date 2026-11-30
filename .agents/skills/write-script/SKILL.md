---
name: write-script
description: Write Channel 2 scripts for 9:16 Shorts (50-75s) and 16:9 Long-Form (6-12 min) using Channel 2's Cinematic Mini-Doc / Hidden Mechanics style, 3 hook variants, voice performance tags, and visual directing shot sheets.
---

# write-script (Channel 2 Script & Voice Director)

Always read `brand/show_bible.md`, `brand/hook_playbook.md`, `brand/memory/episode_log.yaml`, and `brand/channel.yaml` before drafting.

## Anti-Repetition & Smart Bait Check (Mandatory)
1. Read `brand/memory/episode_log.yaml` and pick a `hook_type`, `structure`, `palette`, and `opening_set` that **differ from the previous episode** so YouTube never flags the channel as repetitious/template content.
2. Pick from the 6 classy non-ragebait hook archetypes in `brand/hook_playbook.md` (`impossible_detail`, `polite_myth_flip`, `in_media_res`, `scale_shock`, `unseen_consequence`, `open_riddle`). Never use cheap ragebait or fake claims.
3. Verify Gate 1 items in `brand/proof_checklist.md` before presenting the script.

## Core Identity (Distinct from Channel 1)
- **NO slapstick experimenter mascot.** Channel 2 feels like a sleek, tactile **miniature paper-cut cinema film** — atmospheric, sharp, curious, slightly mysterious, and deeply satisfying.
- **Show, don't lecture:** Every abstract idea must have a physical paper-cut metaphor or 3D miniature prop on screen (a collapsing tower of coins, a ticking brass gear, a glowing map route, a hidden lever behind a wall).
- **Retention Heartbeat:** Trigger a visual state change every **2.5–4 s** in Shorts and every **4–7 s** in Long-Form.

## Required Deliverables in `idea.md` & `script.md`

### In `idea.md`
1. **Core Thesis & Curiosity Gap** (1–2 sentences)
2. **Format & Style Mode:** `Short (9:16, looping)` or `Long (16:9, chaptered)` + mode (`Cinematic Mini-Doc`, `What-If Escalation`, or `Ensemble Story`)
3. **3 Opening Hook Variants** (pick the strongest with the user):
   - *Hook A (Paradox / Contradiction)*
   - *Hook B (Concrete Visual Scene — drop straight into the moment)*
   - *Hook C (Contrarian / Myth-Breaker)*
4. **Verified Facts & Sources** (separate verified facts from dramatized visual metaphors; never invent quotes or statistics).

### In `script.md` (Master Blueprint Stage 1 — natural AI voice)
0. **Write for speaking:** short sentences, one idea each, contractions, everyday words, lists split into lines. Pauses are punctuation: `,` short breath, `...` longer beat (engine inserts a real 0.34 s pause), `|` crisp beat right before the key word. Put a plain-language `[delivery note]` at the START of each line where the tone changes (e.g. `[calm, curious, slightly slower]`); the engine strips it from speech/captions and uses it as VoiceStudio direction until the next note. Max 1–2 CAPS words per section. Add **Before/After** (2–3 examples), **Pronunciation warnings** (→ `pronunciations:`), and a **Voice-tool checklist** (one locked voice, test one sentence, 1–3 hero lines for mirroring).
1. **Part 1 — Clean Narration (numbered lines):** Exact spoken words ready for TTS, with the `[delivery notes]`, `...` and `|` beats above.
2. **Part 2 — Performance Narration:** Exact same words annotated with Channel 2 voice tags mapped to `episode.yaml` overrides:

| Voice Tag | `rate` | `pitch` | `gap` (after prev) | Delivery Note |
|---|---|---|---|---|
| `[STORY]` *(default)* | `+4%` | `+0Hz` | `0.15` | Warm, grounded cinematic storyteller |
| `[INTRIGUE]` | `-2%` | `-2Hz` | `0.30` | Slower, leaned-in, lowering tension |
| `[MOMENTUM]` | `+10%` | `+2Hz` | `0.10` | Building chain of cause-and-effect |
| `[TWIST]` | `+0%` | `-3Hz` | `0.40` | Crisp pause before the reframe; let it land |
| `[DRY]` | `+2%` | `-2Hz` | `0.25` | Understated irony, deadpan clarity |
| `[FINALE]` | `+4%` | `+1Hz` | `0.20` | Resonant callback; loops into line 1 for shorts |

3. **Part 3 — Directing Shot Sheet:** Scene-by-scene table listing:
   - Scene ID & lines covered
   - 3D Diorama Set & Lighting Mood (e.g., *dark mahogany study → golden reveal*)
   - Camera Movement (`push`, `pull`, `orbit`, `truck`, `crane`, `macro`, `cut`)
   - Foreground/Midground/Background Paper Cutouts & Actions
   - Sound Design (stereo pan left/center/right + music mood)
   - On-screen Markup (`[tag]`, `[!banner]`, `[*stamp]`) — max 3 labels on screen, strictly inside safe zones.

4. **Part 4 — Stage 3 Shot List:** `Line | Action & world interaction | Direction of travel | Sprite set | Start→end scale | Camera move | Duration`. The narrator (1.70 m, 8-fps kit from `brand/sprite_kit.md`) walks to every object the narration names, stops at a believable distance, faces/points/looks up, brakes before stopping, crouches before starting, turns via the `turn` set, and changes pose or steps at least every 2 s.
