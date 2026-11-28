# Channel 2 Quick Brief (Token-Saver — Read THIS instead of all full brand/*.md files)

- **Niche & Vibe:** What-If thought experiments + real science & history + light dry modern humor. Grounded storyteller, NEVER slapstick mascot, NEVER ragebait.
- **Anti-Repetition:** Read `brand/memory/episode_log.yaml`. Never repeat the last episode's `hook_type`, `structure`, `palette`, or `opening_set`.
  - Hooks: `impossible_detail` | `polite_myth_flip` | `in_media_res` | `scale_shock` | `unseen_consequence` | `open_riddle`
  - Structures: `mystery_unfold` | `domino_chain` | `timeline_zoom` | `two_sides_clash` | `micro_to_macro`
- **Formats:** Short = 9:16 1080x1920, 55–70 s natural pace, seamless loop (last line trails into line 1, `loop: true`). Long = 16:9 1920x1080, 6–10 min chaptered, no loop.
- **Art Style (Sample B — Theatrical Miniature Diorama Paper-Cut):** Organic human proportions (~6.5 heads, NO geometric blocks), stacked matte cardstock layers with folds/shadows, NO black outlines, flat solid `#808080` grey bg, no floor shadow. Always include `"ref": ["assets/cast/style_ref.png"]`.
- **MULTI-STATE PROPS & CHARACTERS (CRITICAL):**
  - NEVER squash, stretch, or flatten 1 static prop PNG to fake melting, breaking, or moving!
  - Any transforming hero prop MUST have **2–3 distinct drawn states** in `cast.json` (e.g., `car_normal.png` -> `car_smoking.png` -> `car_melted.png`), where states 2 & 3 pass `"ref": ["episodes/<slug>/art/<state1>.png", "assets/cast/style_ref.png"]` so it stays the exact same object.
  - Any recurring character MUST have **3–4 distinct pose/expression states** (`curious`, `explain`, `shocked`, `deadpan`) swapped via `show: [t0, t1]` in `world.yaml`.
  - Budget: up to 8–10 total cutout states for Shorts, 12–16 for Long-Form.
- **Directing (`world.yaml`):** Rotate angles (OTS blurred foreground, high-angle top-down, cutaway cross-section, spotlight close-up, wide scale reveal) — never 2 flat eye-level shots in a row. Sets: `study`, `desk`, `gallery`, `street`, `hills`, `cosmos`, `stage`. Palettes: `midnight_gold`, `parchment_sage`, `crimson_archive`, `twilight_teal`.
- **Audio & Captions:** Voice = `voicestudio` (`brand/channel.yaml`). SFX = shuffled stereo pools (`paper`, `whoosh`, `impact`, `pop`, `click`, `tick`, `reveal`, `riser`, `tension`, `comedy`, `transition`). Music moods: `mystery`, `tension`, `wonder`, `dramatic`, `playful`, `ambient` (switch mid-video with `music_mood:` per scene). Captions = 1–2 words, universal safe zone (`y=0.69`). Prefer in-world prop signs over floating text clutter.
