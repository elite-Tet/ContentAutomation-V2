---
name: publish-kit
description: Generate platform-tailored publish kits (YouTube Long & Shorts, TikTok, Instagram Reels, Facebook Reels), thumbnails (16:9), cover frames (9:16), and mobile-ready video exports after every finished episode.
---

# publish-kit (Multi-Platform Delivery)

Run automatically right after an episode passes final QC (`engine.cli ... full`).

## Deliverables Inside `episodes/<slug>/publish/`
Run `.venv/bin/python scripts/make_publish_kit.py episodes/<slug>` (also runs automatically at the end of `pipeline.py render-final`):
1. **`final_short.mp4` / `final_long.mp4`** + `< 30 MB` mobile copy.
2. **2 A/B Test Thumbnails (Strict Orientation Match):**
   - **Short-Form (`format: short`):** TWO **9:16 vertical** thumbnails (`thumb_A_9x16.jpg` + `thumb_B_9x16.jpg`), with titles locked strictly inside the 1:1 center profile-grid safe zone (`y: 34%–60%`).
   - **Long-Form (`format: long`):** TWO **16:9 horizontal** thumbnails (`thumb_A_16x9.jpg` + `thumb_B_16x9.jpg`), uncluttered bottom-right for YouTube's duration badge.
3. **`publish.md` & `metadata.json`** — Copy-ready package tailored for all 4 platforms:
   - **YouTube (A/B Testing):** **Title A** + **Title B** (`< 65 chars`), full description (hook + breakdown + `0:00` chapters for long-form + sources + 3 `#hashtags`), tags, and 1 Pinned Comment question.
   - **TikTok:** Punchy **short title** (`< 60 chars`) + 4–6 targeted hashtags.
   - **Facebook:** Punchy **short title** (`< 60 chars`) + share/comment prompt + 3–5 hashtags.
   - **Instagram Reels:** Short caption + save/comment cue + hashtags.
