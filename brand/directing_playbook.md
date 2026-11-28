# Channel 2 — Cinematic 2.5D / 3D Directing Playbook

*Distilled from frame-by-frame study of viral 60–69 s 2.5D/3D storytelling shorts (`ref-to-study/`). We borrow the **camera craft, lighting rhythm, and visual clarity** — NEVER copying their characters, art style, or stories.*

---

## 1. The Core Visual Formula
- **2D Paper-Cut Characters Inside Real 3D Perspective Worlds:** Stand our **Sample B Theatrical Paper-Cut** human characters inside real Blender 3D perspective sets (angled floors, foreground depth props, soft shadows, DOF) so every shot reads like a miniature animated movie, never a flat slideshow.
- **Target Runtime (Shorts):** **58–70 seconds** at natural VoiceStudio storytelling pace — never rushed.

---

## 2. Camera Angle Rotation (Never 2 Flat Eye-Level Shots in a Row!)
Rotate deliberately across these **6 cinematic camera angles** in `world.yaml`:
1. **Over-the-Shoulder (OTS):** Place a blurred foreground silhouette/shoulder at `y = -2.2` while the hero/prop speaks in midground (`y = 0.8`). Instant movie depth.
2. **High-Angle / Bird's-Eye Top-Down:** Look down onto a desk, map, ledger, floor, or doorway (`cam z = 5..7`, `look z = -2.5`) for setups, clues, and reveals.
3. **Cross-Section / Cutaway:** Split the frame into above/below or outside/inside (e.g., ground surface + underground chamber, ship deck + ocean depth) — powerhouse technique for **What-If & Science** explainers!
4. **Spotlight Close-Up / Framing Vignette:** Tight lens (`42–50mm`) with dark vignette or window/porthole/doorway framing on a character's deadpan reaction or a key prop.
5. **Wide Scale Reveal:** Pull back (`lens 24–28mm`) to show a tiny human/object beside a massive scale (giant wave, towering stack, entire town) — triggers instant "whoa" retention.
6. **Gentle Push / Pull / Truck:** Keep the camera subtly alive in every shot; use **soft cross-dissolves** for time/dream/memory jumps and **crisp cuts** for punchlines or scale shocks.

---

## 3. Lighting & Color-Temperature Storytelling
Shift lighting temperature between acts so the viewer feels the emotional turn even on mute:
- **Setup / Normal World:** Warm parchment/amber indoor glow (`#FFE5B4`) or crisp daylight.
- **Tension / Mystery / Night:** Deep midnight navy/indigo (`#161B2E` → `#243154`) with a single warm practical spotlight or moonlight beam.
- **Twist / Climax:** High-contrast crimson or golden-amber rim light + subtle atmospheric dust motes.

---

## 4. In-World Diegetic Props Over Floating Clutter
- Prefer **in-world paper props with readable text** (a label on a jar/tin, a sign on a door, a headline on a newspaper, a brass gauge/counter) over slapping 4 floating UI banners on screen.
- Keep captions **ultra-clean**: **1–2 words at a time**, crisp bold parchment + amber active highlight, centered in the lower-middle safe zone (`y = 0.69`), never covering faces.

---

## 5. Multi-State Props & Expressive Character Acting (NO Fake Stretching!)
- **Transforming Props = Multi-State Cutouts:** Whenever a hero prop changes physical state (a car melting, glass cracking, ice freezing, a tower collapsing, a gauge filling), generate **2–3 distinct drawn states** (`prop_1_normal` → `prop_2_mid` → `prop_3_after`, chained from state 1 via `ref`) and swap them cleanly on the exact word beat using `show: [t0, t1]` in `world.yaml`. **NEVER squash, stretch, or flatten a single static PNG to fake a transformation.**
- **Expressive Character Poses:** Give on-screen characters **3–4 distinct pose/expression cutouts** (`curious`, `explain`, `shocked`, `deadpan`) and swap them across beats for lively, tactile stop-motion storytelling.
- Let **understated, deadpan human reactions** (slight eyebrow raise, calm half-smile, quiet stare while something absurd escalates behind them) carry the dry humor — never over-the-top cartoon mugging.
