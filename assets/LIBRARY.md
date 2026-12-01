# Channel 2 Reusable Asset Library

Check this file before generating new images or audio!

## Fonts (`assets/fonts/`)
Bundled cross-platform fonts: `title.ttf`, `bold.ttf`, `label.ttf`, `caption.ttf`, `marker.ttf`.

## Recorded SFX Library & 13 Shuffled Pools (`assets/sfx/lib/` + `engine/sfx.py`)
79 recorded clips automatically deck-shuffled with subtle ±4% pitch variation across 13 pools:
`paper`, `whoosh`, `impact`, `pop`, `click`, `tick`, `reveal`, `riser`, `tension`, `comedy`, `ambience`, `writing`, `transition`.
Use any pool name directly in `episode.yaml` (e.g., `name: paper` or `name: whoosh`) for organic, non-repetitive sound design!

## Music Library (`assets/music/` — 20 Bundled Stereo Tracks + Auto-Shuffle)
6 mood folders auto-shuffled without repeats (`brand/memory/audio_history.json`) and supporting smooth mid-video crossfades via `music_mood:` per scene:
- `mystery/` (4 tracks) · `tension/` (3 tracks) · `wonder/` (4 tracks) · `dramatic/` (3 tracks) · `playful/` (3 tracks) · `ambient/` (3 tracks).
Drop any royalty-free `.mp3` / `.wav` tracks (YouTube Audio Library, Pixabay, Uppbeat) into any mood folder to expand the shuffle pool automatically.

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
- **Narrator sprite kit (`assets/cast/host/`, see `brand/sprite_kit.md`) — DO NOT redraw:** 8-frame cutouts `host_<set>_f1..f8_nobg.png` for `turnaround`, `walk_side`, `walk_front`, `walk_back`, `idle_talk`, `turn`, and 7-frame `reactions`. Auto-wired onto every `char_*` card; identity reference `host_ref.png`. Redraw a missing sheet with `.venv/bin/python scripts/pipeline.py host-kit`.
*(Add other Channel 2 cast libraries here as `<char_name>/<pose>_nobg.png` — zero Channel 1 characters reused.)*

## Props (`assets/props/`)
*(Add reusable Channel 2 cutouts here as `<prop_name>_nobg.png`.)*

## Music Stems (`assets/music/`)
Drop royalty-free `.mp3` or `.wav` loops into `assets/music/<mood>/` (`mystery`, `tension`, `wonder`, `dramatic`, `upbeat`). If a folder is empty, `engine/sfx.py` automatically synthesizes a clean stereo mood bed.
