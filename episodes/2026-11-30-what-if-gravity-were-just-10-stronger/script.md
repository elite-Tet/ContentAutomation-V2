# Script — What If Gravity Were Just 10% Stronger?

- **Format:** 9:16 Short (`~59–63 s`, `speed: 1.05`, seamless loop)
- **Voice:** `voicestudio` (`"Storyteller US"` — single locked Channel 2 voice for every line)
- **Total Words:** ~173 words (13 beats)

---

## Part 1 — Clean Narration

1. Ten percent stronger gravity sounds harmless—right?
2. You wouldn't get crushed—just stuck wearing a fifteen-pound backpack you can never take off.
3. Your heart pumps harder just to feed your brain. Congrats—Earth just booked permanent leg day.
4. Wait—feel that pop in your ears?
5. Gravity drags the whole sky down, squeezing sea-level air ten percent denser—like standing a meter underwater, on dry land!
6. Now look up the ridge—even giant redwoods get humbled.
7. They already cap out near one hundred thirty meters, fighting gravity to sip water.
8. Add ten percent more pull, and Earth's tallest forests shrink over ten meters—shorter, thicker, and weirdly stubby.
9. Manageable, right... until you try to leave the planet.
10. Rockets already sit on a knife-edge: nearly ninety percent fuel, barely three percent cargo.
11. And rocket math is exponential—you burn extra fuel just to lift the extra fuel!
12. Just ten percent more gravity slashes that cargo nearly in half—burning a skyscraper of fuel to launch a glorified microwave.
13. So which bothers you more—permanent leg day, or getting grounded on Earth? Because on paper...

*(Line 13 loops seamlessly directly into Line 1: "...Because on paper... Ten percent stronger gravity sounds harmless—right?")*

---

## Part 2 — Performance Notes (VoiceStudio Pacing & Beats)

- **Global Baseline:** `voice: "Storyteller US"`, `speed: 1.05`, `gap: 0.10`, grounded warm mini-doc storyteller with dry modern wit (never cartoony, never switch voices).

| Line | Speed | Pre-Gap | Delivery & Vocal Inflection |
|---:|---:|---:|---|
| 1 | `1.05` | `0.00s` | Conversational eyebrow-raise; crisp pause on the em-dash, rising curiosity on *"right?"* |
| 2 | `1.06` | `0.15s` | Reassuring start (*"wouldn't get crushed"*), then dry weighted drop on *"never take off."* |
| 3 | `1.04` | `0.12s` | Matter-of-fact setup (*"feed your brain"*); wry, deadpan grin on *"Congrats—Earth just booked permanent leg day."* |
| 4 | `1.08` | `0.28s` | Sudden beat-shift! Quick intrigued catch on *"Wait—"* then bright lift on *"ears?"* |
| 5 | `1.05` | `0.10s` | Rolling momentum building through *"ten percent denser"*, playful punch on *"on dry land!"* |
| 6 | `1.03` | `0.22s` | Guided documentary turn; crisp intrigued inflection on *"get humbled."* |
| 7 | `1.05` | `0.08s` | Clean explanatory rhythm; gentle emphasis on *"one hundred thirty meters"*. |
| 8 | `1.04` | `0.10s` | Measured visual reveal; crisp trio cadence on *"shorter, thicker, and weirdly stubby."* |
| 9 | `0.98` | `0.32s` | **Dramatic pivot pause!** Lower tone, slow deliberate drop on *"leave the planet."* |
| 10 | `1.06` | `0.15s` | Taut tension; razor-sharp contrast between *"ninety percent fuel"* and *"barely three percent cargo."* |
| 11 | `1.08` | `0.10s` | Rising urgency and eureka energy on *"exponential"* and *"extra fuel!"* |
| 12 | `1.03` | `0.14s` | Weighty reveal on *"nearly in half"*, then dry modern comedic land on *"a glorified microwave."* |
| 13 | `1.04` | `0.22s` | Warm, direct viewer dilemma; slight forward lean on *"Because on paper..."* with `0.08s` tail so loop snaps seamlessly into Line 1. |

---

## Part 3 — Visual Shot Sheet (One Cohesive Sunlit 3D Paper Diorama World)

**World Architecture (Procedural Three.js — NO background art in `cast.json`):**
One continuous, brightly lit sunlit miniature paper diorama (`time_of_day: day` across ALL beats, `palette: sunlit_sky_terracotta`, `bobAmp: 0` smooth non-bouncy entrances, camera strictly clamped to eye-level / slight low-angle `z = 0.9–1.9 m` and `y >= -9.8 m` — **NEVER steep top-down over standing 2D cutouts**):
- **Zone A (Near Foreground, `y = 0.5–3.0 m`):** Sunlit coastal town sidewalk (`y = 0.5 m`, narrator `h = 1.80 m`), crisp paper kerbs (`y = 2.6–3.0 m`), terracotta-and-cream shopfronts across the street (`y = 11.5–14.5 m`, `h = 5–8 m`), floating 3D cardstock gravity dial (`1.0g → 1.1g`) and barometric paper cloud deck overhead.
- **Zone B (Midground Ridge, `x = +12..+24 m`, `y = 18..28 m`):** Layered folded-paper green coastal hills featuring our multi-state cardstock hero redwood (`prop_redwood_tall.png` -> `prop_redwood_stubby.png`) flanked by procedural 3D paper pines and a glowing translucent cyan 3D xylem water `tube:`.
- **Zone C (Far Coastal Headland, `x = +28..+42 m`, `y = 22..32 m`):** Sunlit concrete cardstock launchpad with red-and-cream 3D lattice gantry tower and our multi-state cutaway cardstock orbital rocket (`prop_rocket_1g.png` -> `prop_rocket_11g.png`) plus comedic payload reveal (`prop_microwave_sat.png`).

| Beat / Lines | Time (est.) | Camera Travel (Varied, Motivated 3D Motion — Eye-Level / Low-Angle ONLY) | Character Sprite / Multi-State Hero Props | 3D World Action & Floating Paper `tags:` | Music Mood & SFX |
|---|---|---|---|---|---|
| **1. Hook** (L1) | `0.0–2.8s` | Eye-level medium shot on sunlit sidewalk (`z: 1.4m`, `lens: 36mm`, `arc_deg: +3°`, `handheld: 0.03`). *(Exact Frame 0 loop anchor!)* | `char_curious.png` (sidewalk `y=0.5`) | Bright miniature coastal street; 3D floating paper tag unfolds smoothly: `• 1.0g → 1.1g` (`10.79 m/s²`). | `playful` · `pop` + crisp `paper` unfold |
| **2. Weight & Leg Day** (L2–L3) | `2.8–11.8s` | Tight close-medium push-in (`lens: 46mm`, `z: 1.4m → 1.1m` subtle drop to lower eye-level, `arc_deg: -6°`) to sell gravitational weight. | Swap -> `char_heavy_slump.png` (stuffed backpack, subtle 1° sway, `bobAmp: 0`) | Subtle downward cardstock chevron arrows press gently overhead; small glowing crimson heartbeat ring pulses beside chest; tag: `• +15 LBS NONSTOP`. | `playful` · heavy `impact` thump + `tick` pulse |
| **3. Ear-Pop & Heavy Sky** (L4–L5) | `11.8–21.5s` | Dynamic wide low-angle tilt-up (`z: 0.9m`, `lens: 28mm`, `arc_deg: +15°`, `ease: snap`) framing sky & terracotta rooftops overhead. | Swap -> `char_shocked_ears.png` (L4), then -> `char_pointing_up.png` (L5) | Overhead 3D procedural paper clouds physically compress downward ~10% toward rooftops; golden pressure-contour rings settle down; tag: `• AIR PRESSURE +10%` (`111.4 kPa`). | Switch -> `wonder` · crisp `pop` (ear pop) + `whoosh` compress |
| **4. Giant Redwoods** (L6–L8) | `21.5–34.8s` | Smooth lateral tracking dolly right into Zone B (`z: 1.5m → 1.9m`, eye-level / gentle hero low-angle looking slightly up — NO top-down, `lens: 30mm → 38mm`, `arc_deg: -14°`). | `char_pointing_up.png` (L6–L7) -> `char_explaining_hands.png` (L8); **Multi-State Prop:** `prop_redwood_tall.png` (L6–L7) swaps via `show:` -> `prop_redwood_stubby.png` (L8) | Glowing cyan 3D `tube:` pulses upward beside tall redwood (`• HYPERION: 116m`, `• MAX LIMIT: 130m`); on L8 crisp cardstock swap reveals shorter, thicker stubby redwood (`• -10m CEILING`). | `wonder` · `whoosh` pan + `paper` rustle + `click` swap |
| **5. Space Pivot & Rocket Math** (L9–L11) | `34.8–48.8s` | Dramatic pause beat, then grand wide parallax dolly right across sunlit bay to Zone C (`y: -6.5m`, `z: 1.6m`, `lens: 26mm → 38mm`, `arc_deg: +16°`). | `char_explaining_hands.png` (L9) -> `char_pointing_up.png` (L10–L11); **Multi-State Prop:** `prop_rocket_1g.png` (L9–L10) swaps via `show:` -> `prop_rocket_11g.png` (L11) | Cutaway rocket on sunlit launchpad (`• ~90% FUEL`, `• ~3% CARGO`) swaps on L11 to swollen extra-booster strained rocket (`• Δv = ve ln(m0/mf)`) with glowing amber 3D fuel bar surging upward. | Switch -> `tension` · `riser` + `reveal` + mechanical `click` |
| **6. Microwave Punchline** (L12) | `48.8–56.8s` | Hero low-angle close-up (`z: 1.2m`, `lens: 48mm`, `arc_deg: -10°`, `ease: snap`) framing foreground narrator + nosecone payload reveal against bright daylight sky. | `char_deadpan_facepalm.png` foreground left; **Hero Prop** `prop_microwave_sat.png` unfolds cleanly out of `prop_rocket_11g.png` nose fairing! | Strained rocket vents bright paper smoke rings (`• PAYLOAD -50%`); tiny paper microwave-satellite unfolds solar wings serenely in bright blue sky. | `tension` -> cheeky `comedy` sting + rocket rumble `impact` + `pop` |
| **7. Dilemma & Seamless Loop** (L13) | `56.8–62.0s` | Smooth motivated sweep left & back onto Zone A sunlit sidewalk (`z: 1.4m`, `lens: 36mm`, `arc_deg: +14° → 0°`), locking onto exact Frame 0 framing & lighting! | Swap back -> `char_curious.png` on sidewalk | Floating paper tag `• 1.0g → 1.1g` resets cleanly as camera locks onto Frame 0 for invisible loop seam (`MAD < 3.0`). | Crossfade -> `playful` · smooth `transition` whoosh |
