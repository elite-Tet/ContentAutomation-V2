# Channel 2 Quick Brief (Token-Saver — Read THIS instead of all full brand/*.md files)

- **Niche & Vibe:** What-If thought experiments + real science & history + light dry modern humor. Grounded storyteller, NEVER slapstick mascot, NEVER ragebait.
- **Anti-Repetition:** Read `brand/memory/episode_log.yaml`. Never repeat the last episode's `hook_type`, `structure`, `palette`, or `opening_set`.
- **Formats:** Short = 9:16 1080x1920, **55–68 s** snappy pace, seamless loop (`loop: true`). Long = 16:9 1920x1080, 6–10 min chaptered, no loop.
- **Voice Pacing (CRITICAL):** `provider: voicestudio`, `speed: 1.15`, `gap: 0.08` (only `0.25` before a big twist). Never slow down below `1.05` — keep narration connected, smooth, and energetic like viral shorts!
- **Art Style (Sample B — Theatrical Miniature Diorama Paper-Cut):** Organic human proportions (~6.5 heads, NO geometric blocks), stacked matte cardstock layers, NO black outlines, flat solid `#808080` grey bg, no floor shadow. Always pass `"ref": ["assets/cast/style_ref.png"]`.
- **MULTI-STATE PROPS & CHARACTERS (CRITICAL — ZERO EMPTY ROOMS!):**
  - NEVER have only 2 props for a whole video, and NEVER have empty rooms! Every single station/shot MUST have visible hero props, characters, or in-world visual diagrams.
  - Any transforming hero prop MUST have **2–3 distinct drawn states** in `cast.json` (e.g., `car_normal.png` -> `car_smoking.png` -> `car_melted.png`), chaining states 2/3 via `"ref": ["episodes/<slug>/art/<state1>.png", "assets/cast/style_ref.png"]`.
  - Include **Sample B human characters** (3–4 poses/expressions: `curious`, `explain`, `shocked`, `deadpan`) reacting to the action!
  - Budget: 7–10 cutout states for Shorts, 12–16 for Long-Form.
- **3D Directing & Camera Guardrails (`world.yaml`):**
  - Match `time_of_day: day` for daytime/sunlight stories (`street`, `hills`, `study`); use `night` ONLY for night/mystery stories!
  - Set `samples: 16` (2x faster EEVEE renders, identical look on matte paper).
  - Keep cameras **near eye-level (`z = 0.2..2.2`)** when shooting standing vertical cards — NEVER use steep top-down cameras (`z=6` -> `z=-2.5`) onto vertical cutouts (it squashes them flat!). Only use top-down on flat `tilt: -90` tabletop props (maps/blueprints).
  - Never pull camera past `y = -9.8` so backdrop wall edges stay cleanly out of frame.
  - Animate real movement every 3–5 s: swap multi-state props (`show: [t0, t1]`), move cards (`move:`), draw glowing 3D `tubes:` (sunbeams, energy rays, trajectories), shift camera angles & lenses!
- **Thumbnails & Publish Hooks (`publish/hooks.json`):** Always write `episodes/<slug>/publish/hooks.json` with `thumb_A` (2–3 punchy words, e.g. `"SUN MELTED CARS"`), `thumb_B` (`"GLASS DEATH RAY"`), `title_A`, `title_B`, `tiktok_title`, `fb_title`, and `pinned_comment`.
- **Audio & Captions:** Shuffled stereo SFX pools (`paper`, `whoosh`, `impact`, `pop`, `click`, `tick`, `reveal`, `riser`, `tension`, `comedy`, `transition`). Switch music moods mid-video via `music_mood:` per scene (`mystery`, `tension`, `wonder`, `dramatic`, `playful`, `ambient`).
