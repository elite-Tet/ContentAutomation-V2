# Channel 2 — Paper-Cut 2.5D / 3D Video Studio Rules

Workspace for producing narrated, paper-cut **2.5D / 3D World** explainer and mini-documentary videos in both **Long-Form (16:9 1080p)** and **Short-Form (9:16 1080×1920)** for YouTube, TikTok, Instagram Reels, and Facebook Reels.

## Before Every Episode
1. Read `brand/channel.yaml`, `brand/director_master_prompt.md`, `brand/show_bible.md`, `brand/hook_playbook.md`, `brand/directing_playbook.md`, `brand/proof_checklist.md`, and `brand/memory/lessons.md`.
2. Read `brand/visual_style.md` or `brand/art_prompts.md` whenever generating new art or building a 3D set.
3. Follow the Antigravity skills under `.agents/skills/`:
   - `make-video` — full end-to-end production workflow
   - `write-script` — Channel 2 scriptwriting, 3-hook variants, and voice direction
   - `build-3d-world` — declarative `world.yaml` Blender 3D/2.5D paper diorama design
   - `publish-kit` — multi-platform packaging (YouTube, TikTok, IG Reels, FB Reels)

## Creative Gates (NEVER Skip)
1. **Script Gate:** Write `idea.md` (concept card, 3 hook options, verified facts + sources) and `script.md` (clean narration + performance narration + directing shot sheet). **Stop and wait for user approval.**
2. **Cast & Art Gate:** Check `assets/LIBRARY.md` first. Generate/list only missing cutouts, show `previews/cast_sheet.png`, and **wait for approval**.
3. **Draft / Storyboard Gate:** Before any full 1080p Blender render, render `--draft` stills/storyboard (`previews/storyboard.png` + `previews/safezones.png`) and **wait for approval**.
4. **Feedback Rule:** When the user gives feedback, summarize what you understood + planned fixes, ask *"Any more feedback?"*, and wait for a clear yes before re-rendering.
5. **Post-Approval Cleanup:** Once final video is approved, run `.venv/bin/python -m engine.cli <episode.yaml> cleanup --apply` so heavy Blender frames don't fill disk.

## Technical Rules
- **Python:** Always use `.venv/bin/python` (packages live in `.venv`).
- **Declarative first:** Author episodes in `episodes/<YYYY-MM-DD>-<slug>/episode.yaml` and `world.yaml`. Never hardcode raw frame numbers — always use voice time-refs (`"3:word"`, `"5$+0.2"`).
- **Render speed:** Render Blender 3D worlds at **15 fps** (tactile stop-motion feel, 2× faster) composited into a **30 fps** output where captions, kinetic tags, and 2D effects stay silky smooth.
- **Defaults:**
  - Short-Form: `1080x1920` (9:16), 30 fps, seamless loop (last line trails into line 1, last frame matches frame 0, loop seam MAD < 3.0).
  - Long-Form: `1920x1080` (16:9), 30 fps, chaptered, mid-video teaser CTA + calm 10 s end-screen card, optional `clips:` section for auto-repurposing 9:16 shorts.
  - Audio: Stereo mix with X-panned SFX, voice-ducked mood music, two-pass EBU R128 `-14 LUFS` / `-1 dBTP`.
  - Safe Zones: Every vertical short must pass Universal Safe-Zone QA (`x: 6%–84%`, `y: 13%–75%` for text/captions/key faces across YouTube Shorts, TikTok, Instagram Reels, and Facebook Reels).
- **Memory:** Log every user feedback point as ONE concise line in `brand/memory/lessons.md` (keep under 40 lines). Log voice tests in `brand/memory/voices.md`.
