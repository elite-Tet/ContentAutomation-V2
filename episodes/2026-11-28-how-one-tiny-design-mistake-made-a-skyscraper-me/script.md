# How One Tiny Design Mistake Made a Skyscraper Melt Cars — Script

Hook: `unseen_consequence` (Option A) · Structure: `domino_chain` · Palette: `crimson_archive` · Set: `street`

## Part 1: Clean Narration
1. Across a London street, a parked car began to scorch.
2. The building above it looked perfectly fine.
3. It was 20 Fenchurch Street, nicknamed the Walkie-Talkie.
4. Its south face curves inward, like the inside of a spoon.
5. A curve like that can work as a mirror.
6. Sunlight bounced off the glass and gathered into one hot patch on the pavement.
7. In 2013, that patch found a parked Jaguar. Its trim scorched.
8. A barber shop's doormat scorched too, and the press called it the Walkie Scorchie.
9. The shape had looked elegant on paper. The sun simply hadn't been consulted.
10. The architect, Rafael Viñoly, later admitted: "We made a lot of mistakes with this building."
11. The fix was unglamorous: metal fins, about 38 centimeters long, fixed across the curved face to shade the glare.
12. The lesson: a beautiful shape can aim the sun before a single brick is laid.
13. Would you have caught it on the drawings?
14. It all began with one elegant curve.

*(About 165 words, roughly 60–65 s at the channel's natural pace. Line 14 trails into line 1 for the seamless loop.)*

## Part 2: Performance Narration
Delivery: calm, dry, a little wry. Slight pause before "hot patch." Lean on "simply hadn't been consulted" with a deadpan beat. No mugging.

1. [STORY, hushed, slow] Across a London street, a parked car began to scorch. *(pause 0.3 s)*
2. [STORY, neutral] The building above it looked perfectly fine.
3. [STORY, neutral] It was 20 Fenchurch Street, nicknamed the Walkie-Talkie.
4. [STORY, descriptive, hands-on tone] Its south face curves inward, like the inside of a spoon.
5. [EXPLAIN, quick and clear] A curve like that can work as a mirror.
6. [EXPLAIN, rising] Sunlight bounced off the glass and gathered into one hot patch on the pavement. *(beat)*
7. [STORY, short, flat] In 2013, that patch found a parked Jaguar. *(pause)* Its trim scorched.
8. [STORY, light, almost amused] A barber shop's doormat scorched too, and the press called it the Walkie Scorchie.
9. [DEADPAN] The shape had looked elegant on paper. *(pause 0.5 s)* The sun simply hadn't been consulted.
10. [QUOTE, read as a quote, measured, a touch of warmth] The architect, Rafael Viñoly, later admitted: "We made a lot of mistakes with this building."
11. [STORY, matter-of-fact] The fix was unglamorous: metal fins, about 38 centimeters long, fixed across the curved face to shade the glare.
12. [TAKEAWAY, calm, certain] The lesson: a beautiful shape can aim the sun before a single brick is laid.
13. [ENGAGE, soft, curious lift] Would you have caught it on the drawings?
14. [LOOP, quiet, trailing off] It all began with one elegant curve.

## Part 3: Visual Directing Shot Sheet
Timing is by voice time-ref (line numbers), never raw frames. Camera angles rotate; no two flat eye-level shots in a row. Captions: 1–2 words, `y = 0.69`, upper, amber active highlight. Keep faces and captions inside the safe zone (`x 6–84%`, `y 13–75%`).

| Scene | Lines | 3D Set | Camera | Visual Action | Sound |
|---|---|---|---|---|---|
| S1 | 1–2 | `street` (dusk) | **Over-the-Shoulder** — blurred pedestrian silhouette at `y = -2.2`, parked car midground `y = 0.8`, tower edge at top | Cold open on the car; faint warm shimmer already on its trim. Slow push-in. | Low street hum, faint ambience, soft tension bed |
| S2 | 3–4 | `street` | **Wide Scale Reveal** — lens 24–28 mm, pull back | Tower prop (`tower_curve_prop`) rises in frame beside a tiny silhouette at street level. The curve is the first thing the eye reads. | Paper reveal whoosh (`pool: whoosh`), soft tick |
| S3 | 5 | `street` | **Cross-Section / Cutaway** — top half: plan view of the concave curve; bottom half: the street | Two light rays bounce off the inner curve and cross to a single point on the pavement. Diagram-quality, clean. | Click (`pool: click`), one soft tick |
| S4 | 6 | `street` | **High-Angle / Bird's-Eye Top-Down** — `cam z = 5..7`, `look z = -2.5` | Camera looks straight down at the pavement. A hot crimson-gold patch grows over the paving stones. | Rising riser (`pool: riser`), low tension |
| S5 | 7–8 | `street` | **Spotlight Close-Up** — 42–50 mm, dark vignette, car trim filling the frame; doormat small in the corner | Crimson rim light on the scorched trim; warm dust motes drift. Hard cut to the doormat. | Impact, short (`pool: impact`), soft hiss |
| S6 | 9 | `desk` (set change, 2 s) | **Spotlight Close-Up** — 50 mm on a paper elevation of the curved tower | The drawing is pale, elegant, and lit cleanly. Sun-glare reflection only in the corner. Deadpan hold. | Single soft tick, room silence |
| S7 | 10 | `gallery` (set change) | **Spotlight Close-Up** — framed paper quote card with a gold frame | Quote card text overlaid as an on-screen graphic (not AI-generated text). Gentle push. | Quiet pop (`pool: pop`) on the card |
| S8 | 11–12 | `street` | **Wide Scale Reveal** — pull back, tower with fins at the curved face | Fins (part of `tower_curve_prop`) read as thin gold lines across the glass. Sun now softened. | Warm reveal (`pool: reveal`), soft ambience |
| S9 | 13 | `street` | **Over-the-Shoulder** — same silhouette as S1 at `y = -2.2` | The viewer's silhouette tilts toward the tower; question hangs in the air. | Soft question tone, quiet |
| S10 | 14 | `street` | **Gentle Push** back to the S1 framing, car in warm shimmer | Seamless loop: the final frame matches the first frame (loop seam MAD < 3.0). Car trim shimmer returns. | Ambience tail that matches S1 start |

**Lighting arc:** S1–S3 are dusk navy with warm practical light. S4–S5 shift to crimson rim light and gold highlights (the climax). S6–S8 cool back to parchment (`#F4ECD8`) as the fix arrives. S9–S10 return to dusk for the loop.

**Cutouts used:** `art/tower_curve_prop.png`, `art/parked_sedan_prop.png` (see `art/cast.json`). The street, the pedestrian silhouette, and the camera setups come from existing sets (`engine/sets.py`) and the directing playbook.
