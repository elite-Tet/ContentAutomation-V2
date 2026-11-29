# Channel 2 — Cinematic 2.5D / 3D Directing Playbook

*Distilled from frame-by-frame study of viral 60–69 s 2.5D/3D storytelling shorts (`ref-to-study/`). We borrow the **camera craft, lighting rhythm, and visual clarity** — NEVER copying their characters, art style, or stories.*

---

## 1. The Core Visual Formula
- **2D Paper-Cut Characters Inside Real 3D Perspective Worlds:** Stand our **Sample B Theatrical Paper-Cut** human characters inside real Blender 3D perspective sets (angled floors, foreground depth props, soft shadows, DOF) so every shot reads like a miniature animated movie, never a flat slideshow.
- **Target Runtime (Shorts):** **58–70 seconds** at natural VoiceStudio storytelling pace — never rushed.

---

## 2. Reference-Video Kinetic Camera Language (Never Flat or Static!)
Match the high-retention camera craft of `ref-to-study/` — hero characters/props should fill **50–70% of the vertical frame** with clear foreground/midground/background parallax, and EVERY shot must move purposefully:
1. **Snap Push-In / Punch-In (`ease: snap`, lens `32 -> 48`):** Fast punchy ease-out push into a character's deadpan reaction or a key prop on the exact punchline word!
2. **Parallax Orbit Arc (`arc_deg: 16..24` or `-16..-24`):** Swing the camera in a smooth 3D arc around the hero so foreground props/counters and background walls slide past each other with rich miniature depth.
3. **Over-the-Shoulder (OTS) + Foreground Depth Prop:** Place a slightly blurred foreground shoulder/prop/railing at `y = -2.2` while the hero acts in midground (`y = 0.5`).
4. **Dutch Tilt / Tension Roll (`roll: [-2.5, 2.0]` + `handheld: 0.04`):** Subtle organic handheld breathing on every shot, plus a slight `±2–3°` camera roll on shocking reveals, chaos, or tension beats.
5. **Cross-Section / Cutaway + Crane Reveal:** Start high on an upper detail (satellite, glowing wire, window) and crane down to eye-level (`z = 2.0 -> 0.4`) into the character or flat tabletop prop (`tilt: -90`).
6. **Whip-Pan / Multi-Beat `path:`:** Use 3–4 voice-synced keyframes (`path:`) with `ease: whip` or `snap` so the camera darts cleanly between two subjects mid-line instead of sitting still!

---

## 5. Story-Matched Character Acting, 3D Science Models & Paper Tags (Channel 1 Spark → Mosquito Craft!)
Borrow the exact craft from Channel 1's best videos (`circuit` [spark], `moon-phases`, `sky-blue-sunset`, `mosquito-dark`):
- **One Cohesive Miniature 3D Film Set (`moon-follow` Real Depth Planes & 1:1 Scale!):**
  Model street/outdoor prop placement directly on Channel 1's **`moon-follow`** real-world meter layout (NEVER cram cars/buildings together or shove small props in front of the lens!):
  - **Sidewalk (`y = 0.5`):** Humans at true scale (`h = 1.8m`), pavement props (`h = 0.4–0.7m`).
  - **Road (`y = 4.0..5.0`):** Parked cars at true scale (`h = 1.55–1.8m`, slightly shorter than a human — NEVER `h = 2.4m` at `y = -0.4`!).
  - **Across the street (`y = 11.5..15.0`):** Shops/houses (`h = 5–9m`), Skyscrapers (`h = 20–26m` towering behind!).
  - **Use 3D Camera Dolly/Zoom Instead of Faking Scale:** Dolly the camera IN close (`y = 1.2, lens = 48mm`) for car/detail close-ups, and pull OUT (`y = -6.5, lens = 26mm`) to reveal massive buildings towering overhead!
- **Floating 3D In-World Paper Tags (`tags:`):** Float crisp cream paper tags (`• SUNBEAM`, `• CONCAVE GLASS`, `• FOCAL POINT`, `• 117°C`) directly above key objects in 3D space when explaining the science/mechanics, hiding them in reaction close-ups.
- **Story-Matched Character Acting ONLY:** Character movement & poses MUST match the exact sentence being spoken (curious glance, pointing up at the sky/building, holding a magnifying glass/thermometer, leaning in, shocked reaction on impact, calm deadpan on the twist — with subtle 1–2° breathing sway & 0.3–0.5 camera turn). **NEVER put a running/walking cycle on a line where the character isn't actually running in the story!**
- **Multi-State Props & Targeted Action Cycles:** Whenever a prop transforms (`car_normal` → `car_smoking` → `car_melted`) or pulses/flickers, swap distinct `rmbg` cutouts on the exact word beat (`show: [t0, t1]` or `frames:`). **NEVER squash, stretch, or flatten 1 static PNG.**
- **Rich Multi-Frame Storyboard (24–36 tiles):** Always render 2–3 frames per shot (`--draft --stills`) so the user can inspect start → action → end of every beat before approving full render.
