---
name: build-3d-world
description: Design and render Channel 2's hybrid Three.js + Remotion 3D worlds with procedural hand-painted textures, world ink outlines, thin-lens DOF, HDR bloom, and Gemini paper-cut characters (NOINK billboards with scene lighting) + safe-zone kinetic captions.
---

# build-3d-world (Three.js + Remotion + Gemini Paper-Cut Characters)

Channel 2 renders native **30 fps** hybrid 3D/2D animations inside `studio3d/` using **Three.js + `@remotion/three`** (GPU-accelerated via macOS Chrome ANGLE/Metal) — replacing slow Blender headless renders and eliminating background-prop scale mismatches.

## Core Architecture (`studio3d/src/core/`)
1. **100% Code-Generated 3D Worlds (Zero Gemini Background Props!):**
   - Never generate buildings, streets, cars, trees, or backgrounds with Gemini.
   - Build all 3D geometry procedurally in `world_kit.ts` (streets, sidewalks, kerbs, brick/plaster buildings, skyscrapers, vehicles, rooms, machines) using `twoToneMat()` + procedural hand-painted Canvas2D textures from `paint.ts` (`asphalt`, `sidewalk`, `brickFacade`, `plasterFacade`, `glassTower`, `roofTiles`, `grass`, `cobble`).
   - Always register background buildings in `cullSightLine()` so the camera never clips through a wall.
2. **Gemini Paper-Cut Characters Only (`character.ts`):**
   - Generate **only characters & hero story sprites** with Gemini, cut cleanly with local `/Users/macbook/.local/bin/rmbg`, and stage in `studio3d/public/ep/<slug>/`.
   - Load them with `PaperCharacter` (automatically placed on the **`NOINK`** layer so world ink never outlines their quad, lit by **`cardShade()`** so they inherit the 3D scene sun tint & shadow gradient, grounded by **`blobMaterial`** soft contact shadows, with `unfold` / `pop` / `slide_up` paper entrances and walk bob).
3. **Calibrated Post-Processing Stack (Order Matters!):**
   - `InkPass` (world-only black ink outlines 5.1→3.3 px) → `LensBlur.pre` → `LensBlur.main` (thin-lens DOF focused on the character's eyes; `cInf: 0` for wides, `11–15` for CUs) → `BloomEffect` (HDR emissives > 1.0 only) → `ToneMappingEffect(NEUTRAL)` → `GradeEffect` (`day` / `golden` / `night`).
4. **Measured Camera Grammar (`camera.ts`):**
   - Zero dead static holds (automatic 0.22%/f creeping push-in on holds).
   - Hard cuts on big jumps; `smootherstep` glides (18–40 f) within a set.
   - 7-frame sign-flipping impact kicks (`KICKS`), 4–5° Dutch rolls on tension, 4-frame white flash after the hook (`FLASH_AT`).
   - Land visual reactions **0–3 frames before** the spoken word in `words.json`.
5. **Safe-Zone Kinetic Captions (`Captions.tsx`):**
   - **ON by default** (`captions !== false`), positioned cleanly inside the Universal 9:16 Safe Zone (`x: 7%–83%`, `y: 65%–74%`).

## Fast Commands (from `studio3d/`)
- **Typecheck:** `npm run typecheck`
- **Fast Storyboard Stills (Gate 3):**
  ```bash
  node scripts/stills.mjs <CompositionId> out/<slug>_stills/f_ 15,120,210,295,395,495 0.5
  ```
- **Final 30 fps MP4 Render (Gate 4):**
  ```bash
  node scripts/render.mjs <CompositionId> out/<slug>.mp4 1.0 17
  ```
- **Frame-by-Frame QA (`engine/short_qa.py`):**
  ```bash
  .venv/bin/python engine/short_qa.py studio3d/out/<slug>.mp4 episodes/<slug>/qa
  ```
  Checks every frame for black frames, unplanned white flashes, frozen spans (≥12 f), unplanned pop spikes (>3× median), per-shot luma/saturation, and EBU R128 loudness.

## Three.js Narrator, Scale & Visibility (current default engine)
- Narrator: one `char_narrator` card, `h: 1.70`, `show: ["start","end"]`, driven by `path:` keyframes (`at:` time-ref, `pos: [x, 0.0, z]`, `action: walk|idle_talk|reactions|turn|<extra>`, optional `pose_idx`). The 8-frame kit in `assets/cast/host/` (see `brand/sprite_kit.md`) is auto-wired; extra poses via `sprite_sets: {name: [png]}`. Walk = 8 fps stride-locked (no foot sliding), idle/talk 6 fps, run 10 fps; direction picks front/back/side sets, side auto-flips.
- Scale is enforced at compile (`engine/three_runner._real_world_height`): humans 1.55–1.85 m, trees ≥ 6 m, redwoods ≥ 9 m, rockets ≥ 7 m, buildings ≥ 7 m, cars 1.35–1.7 m; props in one category keep their relative sizes. Opt out per card with `scale_lock: true`.
- Ink outline is baked into every staged cutout (`_ink.png`); `outline: false` disables it.
- Visibility gate (`ensure_characters_visible`): renders 1/4-res mask stills (character white, world + props black, occlusion kept) for 3 frames per shot; any shot with < 0.2 % character pixels is auto-reframed up to 3× and the render stops with `previews/visibility_report.txt` if it still fails. Cached by scene hash in `previews/visibility_cache.json`.
