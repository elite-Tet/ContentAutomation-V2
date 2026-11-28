# Channel 2 Reusable Asset Library

Check this file before generating new images or audio!

## Fonts (`assets/fonts/`)
Bundled cross-platform fonts: `title.ttf`, `bold.ttf`, `label.ttf`, `caption.ttf`, `marker.ttf`.

## Recorded SFX Library (`assets/sfx/lib/`)
79 categorized recorded clips (paper folds, lands, page turns, clicks, glints, ticks, whooshes, pops, booms, chimes, hums) plus procedural synth fallbacks in `engine/sfx.py`.

## Built-In 3D Blender Paper Diorama Sets (`engine/sets.py`)
- `study` — Midnight wood-panel study with window, bookshelf, lamp, and warm desk surface
- `desk` — Tabletop miniature workbench for close-up diagrams, coins, ledgers, and circuits
- `gallery` — Archival museum wall with framed paper exhibits and dramatic spotlights
- `street` — Layered miniature town street with facades, streetlamps, and foreground silhouettes
- `hills` — Multi-plane parallax countryside / mountains (supports `day`, `dusk`, `night`)
- `cosmos` — Deep starfield diorama with layered paper planets/orbits and volumetric haze
- `stage` — Minimalist paper-theater spotlight stage for bold comparisons & thought experiments

## Characters (`assets/cast/`)
- **Locked Style Reference (Sample B — Theatrical Miniature Diorama Paper-Cut):** `assets/cast/style_ref.png` (`assets/cast/style_ref_nobg.png`)
*(Add Channel 2 cast libraries here as `<char_name>/<pose>_nobg.png` — zero Channel 1 characters reused.)*

## Props (`assets/props/`)
*(Add reusable Channel 2 cutouts here as `<prop_name>_nobg.png`.)*

## Music Stems (`assets/music/`)
Drop royalty-free `.mp3` or `.wav` loops into `assets/music/<mood>/` (`mystery`, `tension`, `wonder`, `dramatic`, `upbeat`). If a folder is empty, `engine/sfx.py` automatically synthesizes a clean stereo mood bed.
