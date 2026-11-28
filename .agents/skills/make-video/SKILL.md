---
name: make-video
description: End-to-end production workflow for Channel 2 paper-cut 2.5D/3D explainer and mini-doc videos (both 9:16 Shorts and 16:9 Long-Form) for YouTube, TikTok, Instagram Reels, and Facebook Reels. Use whenever the user asks to create, revise, render, or repurpose an episode in Video_channel2.
---

# make-video (Channel 2 Production Pipeline)

Python: `.venv/bin/python`. Episode directory: `episodes/<YYYY-MM-DD>-<slug>/`.

## Step 0: Prep & Scaffold
1. Read `brand/channel.yaml`, `brand/show_bible.md`, and `brand/memory/lessons.md`.
2. Scaffold the episode:
   ```bash
   .venv/bin/python scripts/new_episode.py "<Title>" --format short|long
   ```

## Step 1: Concept, 3 Hooks & Script (STOP — WAIT FOR OK)
Follow `.agents/skills/write-script/SKILL.md`:
- Write `idea.md` (premise, target format, 3 distinct opening hooks, verified facts with sources).
- Write `script.md` (Part 1: Clean Narration, Part 2: Performance Narration with emotion/pause/emphasis tags, Part 3: Visual Directing Shot Sheet).
- Present the 3 hooks + script to the user and **wait for approval**.

## Step 2: Cast, Props & Art Sheet (STOP — WAIT FOR OK)
- Check `assets/LIBRARY.md` first — reuse existing cutouts whenever possible.
- For new characters/props, give ready-to-paste prompts using `brand/art_prompts.md` (Channel 2's warm parchment + midnight ink + amber gold cardstock style lock).
- Cut sprite sheets or remove backgrounds with `scripts/cut_sheet.py`.
- Build `previews/cast_sheet.png` and **wait for approval**.

## Step 3: Voice & Alignment
- Populate `episode.yaml` with approved lines, voice settings, per-line emotion overrides, and inline markup (`[tag]`, `[!banner]`, `[*stamp]`, `[~sfx]`, `[^badge]`).
- Generate audio + word-level timestamps:
  ```bash
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml voice
  ```

## Step 4: Declarative 3D World & Fast Draft Storyboard (STOP — WAIT FOR OK)
Follow `.agents/skills/build-3d-world/SKILL.md`:
- Author `world.yaml` using voice time-refs (`"3:word"`, `"5$+0.2"`) — never raw frame math.
- Run lint + fast low-res draft stills + preview QA + safe-zone overlay:
  ```bash
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml lint
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml world --draft --stills
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml preview
  ```
- Inspect `previews/qa.txt`, `previews/storyboard.png`, `previews/sheet_small.png`, and `previews/safezones.png`. Fix any overlap/safe-zone issues first.
- Send the labelled storyboard to the user and **wait for approval** before full 1080p Blender rendering.

## Step 5: Full Render, Stereo Mix & Automated QC
- Render full-resolution 15 fps Blender 3D shots (shot-cached — only changed shots re-render):
  ```bash
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml world
  ```
- Composite 30 fps video + captions + 2D paper overlays + stereo spatial audio mix + automated QC:
  ```bash
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml full
  ```
- Verify QC output:
  - Duration matches voice length (±0.15 s)
  - Loudness mastered to `-14 LUFS`, true peak `<= -1.0 dBTP`
  - Flash rate `<= 3/s`, no frozen stretches `> 1.5 s`
  - Shorts: loop seam MAD `< 3.0` (frame 0 vs last frame)
  - Safe-zone compliance for YouTube Shorts, TikTok, IG Reels, and FB Reels

## Step 6: Long-to-Short Repurposing (Optional for 16:9 Episodes)
If `episode.yaml` defines `clips:`, run:
```bash
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml repurpose
```
This re-renders each clip from the exact same 3D Blender world in 9:16 framing into `episodes/<slug>/shorts/`.

## Step 7: Multi-Platform Publish Kit & Delivery
Follow `.agents/skills/publish-kit/SKILL.md` to generate:
- `publish/thumbnail_16x9.jpg` and/or `publish/cover_9x16.jpg`
- `publish/final_mobile.mp4` (`< 30 MB` phone-ready copy)
- `publish/publish.md` (YouTube, TikTok, Instagram Reels, Facebook Reels copy)

## Step 8: Feedback & Cleanup
- On feedback: summarize changes, ask *"Any more feedback?"*, wait for confirmation before re-rendering.
- Append one concise lesson line to `brand/memory/lessons.md`.
- Once approved, clean heavy Blender frames:
  ```bash
  .venv/bin/python -m engine.cli episodes/<slug>/episode.yaml cleanup --apply
  ```
