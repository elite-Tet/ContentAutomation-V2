---
name: publish-kit
description: Generate platform-tailored publish kits (YouTube Long & Shorts, TikTok, Instagram Reels, Facebook Reels), thumbnails (16:9), cover frames (9:16), and mobile-ready video exports after every finished episode.
---

# publish-kit (Multi-Platform Delivery)

Run automatically right after an episode passes final QC (`engine.cli ... full`).

## Deliverables Inside `episodes/<slug>/publish/`
1. **`final_master.mp4`** — Full-quality 1080p master (`1920x1080` long or `1080x1920` short, `-14 LUFS`, H.264 high profile, `+faststart`).
2. **`final_mobile.mp4`** — Re-encoded under `30 MB` (`-crf 23 -preset slow`) for effortless mobile transfer.
3. **`thumbnail_16x9.jpg`** (Long-Form) — Generated via `scripts/make_thumbnail.py` from a clean Blender frame (no burned-in captions), bold 2–4 word paper-cut hook title, high contrast, uncluttered silhouette.
4. **`cover_9x16.jpg`** (Short-Form) — Generated via `scripts/make_thumbnail.py --vertical`, with title locked strictly inside the **1:1 center-crop grid safe zone** (`y: 30%–65%`) so it looks great on Instagram profile grids, TikTok profile tiles, and YouTube Shorts shelves.
5. **`publish.md`** — Copy-ready package tailored for all 4 platforms:
   - **YouTube (Long or Shorts):** 3–4 title options (`< 65 chars`), structured description (hook + key takeaways + `00:00` chapter timestamps for long-form + sources), 3 primary `#hashtags`, comma-separated tags, category, and **1 Pinned Comment question** (matched to the script's engagement trigger).
   - **TikTok:** Short punchy 1–2 line curiosity caption + 4–6 targeted hashtags (`#papercut`, niche tags, `#explained`).
   - **Instagram Reels:** Conversational 2–3 line caption + save/comment prompt + 5–8 clean hashtags.
   - **Facebook Reels:** Direct hook question caption optimized for shares/comments + 3–5 hashtags.
