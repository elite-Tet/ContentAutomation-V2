# How One Tiny Design Mistake Made a Skyscraper Melt Cars

- **Format:** short (9:16, 1080x1920, 55–70 s, seamless loop)
- **Mode:** cinematic_mini_doc
- **Gate:** 1 of 3 (Script Gate). No render, no voice run yet.

## Concept
In September 2013, a parked car across a London street began to scorch. The building above it, 20 Fenchurch Street (nicknamed the "Walkie-Talkie," later the "Walkie Scorchie"), had a south face curved inward like the inside of a spoon. The concave glass focused sunlight into one hot patch on the pavement. The architect's elegant shape had never been tested against the sun.

The episode is a cause-and-effect chain: one curved wall → a beam on the street → a scorched car and a scorched doormat → a public nickname → an admitted mistake and a fix of metal fins.

**Accuracy note on the title:** the root cause was a single large design decision (the concave shape), not a single small detail. "Tiny" is the framing I used; the script says "one elegant curve" so the title is not contradicted by the content. Consider retitling if you want strict accuracy.

## Chosen Settings (all differ from last entry in `brand/memory/episode_log.yaml`: `in_media_res` / `micro_to_macro` / `midnight_gold` / `study`)
| Field | Choice | Why |
|---|---|---|
| hook_type | `unseen_consequence` | The result (scorching car) comes first; the cause comes second. Fits the story exactly. |
| structure | `domino_chain` | Tiny trigger → 3 escalating consequences (beam, car, doormat/nickname) → surprising final state (admitted mistake + fins). |
| palette | `crimson_archive` | Existing palette in `engine/sets.py`. Deep wine-dark walls with crimson accent and gold highlight suit heat and glare. |
| opening_set | `street` | Layered town street with facades and streetlamps, the only set that matches a building-over-car location. |
| ending_style | `riddle_to_hook_loop` | Last line ("It all began with one elegant curve.") trails into line 1. Different from last episode's `callback_loop`. |

**Set note:** the story is about a low afternoon sun. Use `time_of_day: dusk` and confirm `engine/sets.py` `build_station` supports dusk for `street` before render (fallback: `night` with a sun-beam effect).

## 3 Hook Options
**A — Unseen Consequence (SELECTED, recommended)**
> "Across a London street, a parked car began to scorch. The building above it looked perfectly fine."

**B — Scale Shock**
> "One gently curved wall of glass turned a city sidewalk into a spotlight."

**C — Open Riddle**
> "A tower was finished, approved, and admired. So why was a car across the street getting scorched?"

All three are factual, have no insults, no fake controversy, and no "Have you ever wondered" opener.

## Verified Facts & Sources
Verified via WebSearch snippets (standard mode, 2 searches). Primary articles were not all opened in full; status noted.

1. **Concave south face focuses sunlight onto the street.** 20 Fenchurch Street, London, curved glass acts like a concave mirror. — **Verified** (multiple outlets agree)
   - National Geographic: https://www.nationalgeographic.com/history/article/130904-walkie-talkie-building-london-melts-sunlight-physics-science
   - Designboom: https://www.designboom.com/architecture/rafael-vinolys-20-fenchurch-skyscraper-is-melting-cars/
2. **Sept 2013 damage reports.** A parked Jaguar XJ across the street was damaged (trim/parts reported as melted or scorched); a barber shop's doormat was scorched. — **Verified** that damage was reported; exact damaged parts vary by outlet, so narration says only "scorched."
   - Global News: https://globalnews.ca/news/816390/londons-walkie-talkie-skyscraper-melts-cars/
   - NBC News: https://www.nbcnews.com/sciencemain/london-skyscraper-can-melt-cars-set-buildings-fire-8c11069092
3. **Nickname "Walkie Scorchie."** — **Verified** (Dezeen and others)
   - Dezeen: https://www.dezeen.com/2013/09/06/we-made-a-lot-of-mistakes-with-this-building-says-walkie-scorchie-architect-vinoly/
4. **Architect Rafael Viñoly admitted mistakes:** "We made a lot of mistakes with this building." He also said he did not realise it would be so hot. — **Verified** via Dezeen summary (the Guardian interview is the original; not opened).
   - Same Dezeen link as #3.
5. **Fix: metal fins (about 38 cm long) fixed to the curved south face.** — **Verified** (Construction Index)
   - The Construction Index: https://www.theconstructionindex.co.uk/news/view/walkie-scorchie-sun-shade-goes-up-this-month
6. **Cost of the fix.** Estimates conflict: an expert film estimate of about £60,000 vs. a developer's "low single digit millions" long-term figure. — **Not used in script** (sources conflict)
   - ENR: https://www.enr.com/articles/524-spending-millions-to-fix-walkie-talkie-glaring-error
   - Building: https://www.building.co.uk/news/walkie-scorchie-heat-ray-fix-could-cost-millions/5060128.article
7. **Dispute over removed louvers / value engineering** (Viñoly vs. developer). — **Not used** (contested, off-topic for a 60 s short).
8. **Reported £946 damage payment, building height (37 vs 38 storeys, 160 m), 2018 simulation study (Zhu, Jahn & Rein).** — **Unverified / not used** (single-source or conflicting). Do not add to narration without opening the primary source.

## Creative Notes
- Tone: calm, dry, a little wry. No villain. The architect is treated fairly (he owned the mistake).
- Show, don't lecture: the miniature tower prop, the sun-beam, and the scorched car do the work.
- Modern wink (light): "The shape had looked elegant on paper. The sun simply hadn't been consulted."
