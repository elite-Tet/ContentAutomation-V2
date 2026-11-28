# Channel 2 — Proof Checklist (Definition of Done)

Before handing off ANY gate to the user (or Telegram), the agent MUST verify every item below. If something fails, fix it first — never pass broken work to review.

## Gate 1 — Script, Hooks & Variation
- [ ] Checked `brand/memory/episode_log.yaml`: `hook_type`, `structure`, `palette`, and opening `set` differ from the previous episode.
- [ ] `idea.md` includes **3 distinct, non-ragebait hook options** + **verified facts with real sources** (no invented stats/quotes).
- [ ] `script.md` has Clean Narration, Performance Narration (with VoiceStudio `--instruct` / tone tags), and Visual Directing Shot Sheet.
- [ ] Every abstract claim maps to a concrete 3D miniature prop or paper-cut visual action (readable on mute).

## Gate 2 — Art & Cast Cutouts
- [ ] Checked `assets/LIBRARY.md` first — reused existing assets where fitting.
- [ ] All cutouts have clean transparent edges (`*_nobg.png`), full body/object uncropped, no stray text/artifacts, matching Channel 2 palette.
- [ ] Generated `previews/cast_sheet.png`.

## Gate 3 — Draft Storyboard, Safe Zones & 5-Second Test
- [ ] `engine.cli <episode.yaml> lint` passes with **0 errors**.
- [ ] `voice/timings.json` generated at natural pace (VoiceStudio clone or configured provider) — no unnatural rushing.
- [ ] `previews/storyboard.png` generated from `world --draft --stills` (every shot has ≥3 depth layers + intentional camera movement).
- [ ] `previews/qa.txt` shows **0 safe-zone or overlap violations** and `previews/safezones.png` clears YouTube Shorts, TikTok, IG Reels, and FB Reels UI.
- [ ] `previews/test_5s.mp4` (`--test5s`) inspected for real motion, voice naturalness, caption sync, and lighting before full render.

## Gate 4 — Final Master & Multi-Platform Delivery
- [ ] Final QC passes: duration match (±0.25 s), peak `<= -0.5 dB`, loudness `-14 LUFS`, flash rate `<= 3/s`, no freeze `> 1.5 s`, and loop seam `< 3.0` (when looping).
- [ ] `publish/` contains master MP4, mobile `< 30 MB` MP4, `thumbnail_16x9.jpg` and/or `cover_9x16.jpg`, and `publish.md` (YouTube, TikTok, IG Reels, FB Reels).
- [ ] Episode metadata logged in `brand/memory/episode_log.yaml`.
- [ ] After final user OK: `cleanup --apply` executed to free heavy `bgr/` PNG sequences.
