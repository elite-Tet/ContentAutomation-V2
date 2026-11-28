# Channel 2 — Paper-Cut 2.5D / 3D AI Video Studio

A clean, modular Python + Blender + FFmpeg studio for creating **handcrafted paper-cut 2.5D & 3D miniature world videos** in **16:9 Long-Form (1080p)** and **9:16 Short-Form (1080×1920)** for **YouTube, TikTok, Instagram Reels, and Facebook Reels**.

## Quick Start

```bash
# 1. One-shot setup & self-test (checks Python, ffmpeg, Blender, fonts, TTS)
bash setup.sh

# 2. Scaffold a new episode (short or long)
.venv/bin/python scripts/new_episode.py "Why Banks Never Run Out of Cash" --format short
.venv/bin/python scripts/new_episode.py "The Secret History of Paper Money" --format long

# 3. Full declarative pipeline
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml lint
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml voice
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml world --draft   # fast 360p stills/draft
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml preview         # contact sheet + safe zones + QA
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml world           # full 1080p shot-cached Blender render
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml full            # 30fps composite + stereo mix + QC
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml repurpose       # extract 9:16 shorts from 16:9 long-form
.venv/bin/python -m engine.cli episodes/<slug>/episode.yaml cleanup --apply # move heavy bgr/ frames to Trash
```

## Key Upgrades Over v1
- **Declarative `world.yaml`:** Voice-synced 3D camera moves, character pose swaps, walk cycles, lights, and FX — zero hardcoded frame math.
- **Shot-Level 3D Caching + `--draft` Mode:** Only re-renders shots that changed; preview full motion in seconds at 360p/8 samples.
- **15 fps Paper Stop-Motion in 30 fps Output:** 2× faster Blender renders with authentic miniature-theater craft while captions & 2D graphics run at smooth 30 fps.
- **Dual-Format + Long-to-Short Repurposer:** Define `clips:` inside a 16:9 long-form episode to re-render 9:16 vertical shorts from the exact same 3D Blender world.
- **Universal Platform Safe-Zone QA:** Visual overlay & automated bounding-box check for YouTube Shorts, TikTok, Instagram Reels, and Facebook Reels.
- **Pluggable TTS + Stereo Spatial Audio:** Free `edge-tts` default + drop-in ElevenLabs/Gemini/OpenAI TTS adapters, stereo X-panned SFX, mood music stems, and `-14 LUFS` master.
