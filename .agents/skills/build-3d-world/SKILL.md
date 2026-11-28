---
name: build-3d-world
description: Design and render declarative Blender 2.5D/3D paper-cut miniature worlds (world.yaml) synced to voice word timestamps, with cardstock rims, depth fog, DOF, camera paths, shot-level caching, and dual 16:9 / 9:16 framing.
---

# build-3d-world (Declarative Blender Paper Dioramas)

Channel 2 never hardcodes raw frame math in giant Python scripts. Every 3D world is declared in `episodes/<slug>/world.yaml` and automatically synced to `voice/timings.json`.

## Coordinate System (Blender Metres)
- `X`: left (`-`) / right (`+`). Stations sit **14 m** apart (`x = 0, 14, 28...`).
- `Y`: depth (`-` toward camera, `+` deeper into background). Typical camera `y = -8.5..-4.0`, hero cards `y = 0.2..1.5`, backdrop wall `y = 4.5..6.0`, foreground wipe cards `y = -2.2..-1.2`.
- `Z`: height (`floor = -2.6`, eye level `z = 0.6..1.2`).

## Core `world.yaml` Structure
```yaml
fps: 15                       # Rendered at 15 fps for tactile paper stop-motion (2x faster!)
engine: EEVEE                 # Fast GPU/Metal EEVEE with soft shadows + raytracing
samples: 32                   # Draft mode automatically drops to 8 samples @ 360p
paper_rim: 3                  # Auto white torn-cardstock rim (px) on cutout PNGs
fog: {color: "#161B2E", start: 9.0, end: 26.0, density: 0.04}

stations:
  - id: study
    set: study                # Built-in modular sets: study, desk, gallery, street, hills, cosmos, stage
    x: 0
    palette: midnight_gold    # midnight_gold | parchment_sage | crimson_archive | twilight_teal

cards:
  - id: narrator_prop
    png: art/clock_nobg.png
    x: 0.0
    y: 0.8
    z: -2.6
    h: 3.4
    face: 0.35                # Subtle turn toward camera (capped at 25 deg)
    sway: 1.0                 # Subtle paper breath
    show: ["1", "3$"]         # Voice time-refs!

shots:
  - id: s01_hook
    during: ["1", "2$"]
    cam:
      from: [0.0, -7.8, 0.8]
      to:   [0.0, -5.2, 1.0]
      look: [0.0,  0.8, 0.4]
      lens: [32, 42]
      dof: {focus: [0.0, 0.8, 0.4], fstop: 2.8}
    # Optional vertical reframing when repurposing 16:9 -> 9:16:
    cam_9x16:
      from: [0.0, -9.2, 0.8]
      to:   [0.0, -6.5, 1.0]
```

## Directing Rules for Miniature 3D Cinema
1. **Always have ≥ 3 depth planes:** foreground framing element (`y ≈ -1.8`), hero midground (`y ≈ 0.5–1.2`), textured diorama backdrop (`y ≈ 4.5+`).
2. **Never static slideshows:** Every shot moves intentionally (push-in for curiosity, pull-back for reveal, gentle orbit ≤ 25°, or tracking follow).
3. **Hard cut across stations, glide within a set:** Unless following a physical object (a glowing line, coin, or flying letter) across a foreground wipe card, use a crisp cut between stations rather than gliding across empty void.
4. **Always run `--draft --stills` first:** Check framing, lighting, and `previews/storyboard.png` in seconds before committing to a full 1080p render.
5. **Loop shots:** For 9:16 shorts, ensure the last shot's final camera & prop state matches shot 1's opening frame (`loop_to_start: true`).
