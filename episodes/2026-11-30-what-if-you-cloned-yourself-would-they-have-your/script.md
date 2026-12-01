# Script & Directing Sheet — What If You Cloned Yourself — Would They Have Your Fingerprints?

- **Format:** Short (9:16, 1080×1920, 30 fps)
- **Target Duration:** ~60 s (168 words at VoiceStudio `speed: 1.05` + expressive twist pauses)
- **Hook Selected:** Option A (Biometric Betrayal — seamless loop)
- **Palette & Set:** `clinical_mint_coral` on cohesive 3D miniature paper-theater `stage` (`time_of_day: day`)

---

## Part 1 — Clean Narration (Voiceover Script)

1. Your own clone couldn't unlock your phone!
2. Wait—what?! Even with identical DNA?!
3. Yep! They'd match your hair, your laugh, maybe even fool Face ID...
4. ...yet press one thumb to the glass—ACCESS DENIED!
5. Nature already proved it: identical twins share the same DNA, yet zero pairs share fingerprints.
6. Because DNA doesn't draw your prints—it only sets the starting canvas.
7. Around week ten in the womb, tiny cushions called volar pads swell on each fingertip.
8. Then, a 2023 study cracked the secret...
9. Three chemical signals race across the skin in mathematical Turing waves—like ripples colliding in a pond!
10. Where those waves collide, your unique ridges take shape.
11. Now add chaos: your clone feels different blood pressure, amniotic currents, and tiny kicks against the womb wall.
12. Bro really got new fingerprints just for bumping left instead of right!
13. By week twenty-four, the pattern locks for life—and bonus twist, even their irises wouldn't match yours!
14. So tell me—what's the first chore you'd hand off to your clone?
15. Drop it below—just remember...

*(Seamless Loop Seam: Line 15 `"Drop it below—just remember..."` flows straight into Line 1 `"Your own clone couldn't unlock your phone!"`)*

---

## Part 2 — Performance Notes (VoiceStudio Direction & Audio Map)

- **Voice:** `provider: voicestudio`, `name: "Our narrator"`, base `speed: 1.05`, base `gap: 0.10`
- **Audio Mix:** Music `db: -9.0`, `duck_db: -6.5`, stereo SFX `sfx_db: 4.0` (gains `-12` to `-8` dB), EBU R128 `-14 LUFS` / `-1 dBTP`

| Line | Speed | Gap After | Vocal Tone / Delivery | Music Mood | SFX Cue (Pool) |
| :--- | :---: | :---: | :--- | :--- | :--- |
| 1 | `1.08` | `0.18s` | Punchy, bold hook; stress *clone* and *phone* | `playful` | `pop` + `click` (phone buzz) |
| 2 | `1.10` | `0.30s` | Rising disbelief on *"Wait—what?!"*; sharp curiosity | `playful` | `comedy` (record/beat pause) |
| 3 | `1.05` | `0.08s` | Breezy, conspiratorial buildup; trail off on `...` | `playful` | `paper` (clone unfolds) |
| 4 | `1.02` | `0.32s` | Crisp deadpan punch on **ACCESS DENIED!** | `tension` | `impact` + `click` (denied beep) |
| 5 | `1.05` | `0.14s` | Grounded documentary authority; stress *zero* | `mystery` | `whoosh` (camera arc) |
| 6 | `1.00` | `0.22s` | Slower, crystal-clear thesis beat | `mystery` | `reveal` (canvas unfolds) |
| 7 | `1.04` | `0.12s` | Warm tactile wonder; highlight *volar pads* | `wonder` | `pop` (3D pad swells) |
| 8 | `0.98` | `0.34s` | Lean-in intrigue; pause cleanly before the reveal | `wonder` | `riser` (light swell) |
| 9 | `1.06` | `0.12s` | Energetic amazement; crisp articulation on *Turing waves* | `wonder` | `reveal` + `whoosh` (waves radiate) |
| 10 | `1.00` | `0.24s` | Satisfying lock-in cadence | `wonder` | `click` + `paper` (ridges snap) |
| 11 | `1.08` | `0.12s` | Brisk escalating list of chaotic forces | `mystery` | `tick` + `ambience` (soft fluid) |
| 12 | `1.06` | `0.28s` | Dry modern deadpan comedy; let the joke breathe | `playful` | `comedy` (subtle rimshot/pop) |
| 13 | `1.04` | `0.26s` | Clean authority + sly upward flick on *irises* | `wonder` | `reveal` + `pop` (iris ring) |
| 14 | `1.03` | `0.14s` | Warm, direct-to-viewer conversational question | `playful` | `transition` (pull-back) |
| 15 | `1.05` | `0.06s` | Smooth forward momentum into Frame 0 seam | `playful` | `whoosh` (loop return) |

---

## Part 3 — Visual Shot Sheet (Channel 1 Craft × Three.js 3D Miniature Stage)

> **World Design Principle:** ONE cohesive, brightly lit daytime (`time_of_day: day`, `GradeEffect: day`, warm daylight key + soft clinical-mint bounce fill) **3D miniature paper-theater biometric stage** built procedurally in Three.js (`stage`), using smooth motivated eye-level camera travel (`z: 1.15–1.45`, negative-Y camera staging, **zero steep top-down tilts over standing 2D cutouts**) between 4 physical stations on a circular diorama turntable—zero cuts to flat slideshows, zero background sprites in `cast.json`. Safe-zone compliance enforced (`x: 6%–84%`, `y: 13%–75%`) for all faces, hero props, and floating 3D paper tags.

### Shot 1 — The Biometric Betrayal (Lines 1–2 | ~0–5.5 s)
- **Camera:** Eye-level macro push-in (`lens: 46mm`, `y: -3.2 -> -2.3`, `z: 1.35`, subtle `handheld: 0.03`) centered on the procedural 3D **Biometric Scanner Pedestal** on the sunlit mint-cream turntable stage; crisp 4-frame white flash beat (`FLASH_AT`) transitioning into Shot 2.
- **3D Procedural Set + Multi-State Hero Sprite:** Layered cardstock circular stage floor with warm cream rim, upright 3D scanner pedestal mounting `scanner_states_2x2.png` (Cell 1: idle mint thumbprint target), flanked by miniature daylight studio softboxes overhead.
- **Cast & Acting:** `host_curious.png` stands stage-left (`x = -0.65`) inspecting their own thumb. On Line 2 (`"Wait—what?!"`), crisp pop-swap to `host_shocked.png` holding up their phone with subtle 2° recoil sway.
- **3D Paper Tags (`enter: pop`):** `• 100% DNA MATCH` (mint cardstock pill).
- **Loop Anchor:** Frame 0 composition, scanner state (Cell 1), and turntable angle match the final frame of Shot 6 (MAD < 3.0).

### Shot 2 — Meet Your Clone: ACCESS DENIED (Lines 3–4 | ~5.5–13.5 s)
- **Camera:** Wide symmetrical dolly pull-back + gentle orbit (`y: -2.3 -> -5.4`, `z: 1.45`, `lens: 30mm`, `arc_deg: +12`) revealing the full stage as a **mirrored duplicate cutout** of `host_curious.png` unfolds (`enter: unfold`) stage-right (`x = +0.70`) wearing a floating 3D paper badge `• CLONE #2`.
- **3D Procedural Set + Multi-State Hero Sprite:** Between Host and Clone sits the 3D scanner pedestal cycling `scanner_states_2x2.png` cleanly across story beats: Cell 2 (mint Face ID checkmark + soft 3D scan-beam cone sweeping Clone #2's face on `"fool Face ID"`), Cell 3 (scanning pulse rings on `"press one thumb"`), and Cell 4 (**coral-red X denied alert** + 7-frame `KICKS` camera punch + giant embossed paper stamp `ACCESS DENIED` on `"ACCESS DENIED!"`).
- **Visual Easter Egg (Engagement Bait):** For 4 frames right after `"ACCESS DENIED!"`, a tiny micro-tag pops near the pedestal bezel: `TRY PASSCODE: 1234?` before vanishing cleanly.
- **Cast & Acting:** Host swaps to `host_shocked.png` on `"ACCESS DENIED!"`; Clone #2 holds deadpan `host_curious.png` pose staring down at their rejected thumb.

### Shot 3 — Twin Proof & The DNA Canvas (Lines 5–7 | ~13.5–27.5 s)
- **Camera:** Low-hero lateral track (`y: -4.4`, `z: 1.15` subtle low eye-level looking gently up at the towering DNA helix, `arc_deg: -16`, `lens: 36mm`) gliding right across the turntable to the **Genetics & Embryology Exhibit Bench**—an elevated 3D cardstock platform built right into the stage.
- **3D Procedural Set:** Procedural 3D double-helix ribbon sculpture (cream + teal paper rungs) gently rotating on the left; beside it, a sculpted 3D giant cardstock fingertip dome rises out of the bench (`volar pad` swelling gently along Z-axis on Line 7).
- **Cast & Acting:** `host_explaining.png` unfolds stage-left holding the brass magnifying glass aimed directly toward the rising 3D fingertip dome.
- **3D Paper Tags (`enter: slide_up`):** `• IDENTICAL TWINS = 0 MATCHES`, `• WEEK 10: VOLAR PAD`.

### Shot 4 — The 2023 Turing Wave Collision (Lines 8–10 | ~27.5–39.5 s)
- **Camera:** Tight eye-level straight-on macro push-in (`y: -2.5`, `z: 1.35`, `lens: 50mm`, `arc_deg: +5`)—keeping the camera strictly eye-level (no top-down tilt over standing 2D cutouts)—focused squarely on the upright **3D Microscope Display Bezel** facing the viewer.
- **3D Procedural Set + Multi-State Hero Sprite:** Mounted upright inside the 3D circular display bezel is `fingerprint_compare_2x2.png` (`grid: 2x2`, straight-on front elevation) cycling smoothly across 4 states: Cell 1 (smooth volar pad) -> Cell 2 (emerging wave ripples) -> Cell 3 (colliding waves) -> Cell 4 (crisp spiral whorl ridges), framed by three procedural 3D glowing paper-ribbon wave rings (`WNT` mint, `BMP` coral, `EDAR` gold) rippling inward from 3 edge nodes (nail edge, pad center, finger crease).
- **Cast & Acting:** `host_pointing_up.png` stands tucked in the lower-left safe zone (`x = -0.85`), pointing up toward the floating 3D chemical tags.
- **3D Paper Tags (`enter: pop`):** `• WNT (ACTIVATE)`, `• BMP (INHIBIT)`, `• EDAR (SPACING)`.

### Shot 5 — Womb Chaos & The Kick Joke (Lines 11–12 | ~39.5–49.5 s)
- **Camera:** Dynamic counter-orbit medium shot (`y: -4.0`, `z: 1.40`, `arc_deg: +16`, `lens: 34mm`) around a procedural 3D translucent **Amniotic Micro-Environment Diorama Dome** floating above stage-right, followed by a crisp snap-zoom (`lens: 44mm`, `ease: snap`, subtle 3° comedic Dutch roll) on Line 12.
- **3D Procedural Set:** Delicate layered seafoam-glass dome with slowly drifting procedural 3D paper fluid-current ribbons, pulsing tiny coral pressure arrows, and a soft curved cardstock boundary wall that gently nudges the floating fingertip model left (`bump!`).
- **Cast & Acting:** On Line 12 (`"Bro really got new fingerprints just for bumping left instead of right!"`), snap-zoom onto `host_shocked.png` while two contrasting 3D embossed paper fingerprint medallions (whorl vs. loop) spin apart above the dome.
- **3D Paper Tags (`enter: pop`):** `• BLOOD PRESSURE`, `• FLUID CURRENTS`, `• BUMPED LEFT`.

### Shot 6 — Week 24 Lock, Iris Twist & Seamless Loop Return (Lines 13–15 | ~49.5–60.0 s)
- **Camera:** Eye-level pull-back & reverse arc return (`y: -4.0 -> -3.2`, `z: 1.35`, `arc_deg: 0`, `lens: 46mm`) returning smoothly to the EXACT Frame 0 framing of the Biometric Scanner Pedestal.
- **3D Procedural Set:** Two glowing procedural 3D layered paper iris rings (intricate radiating teal & amber spokes with visibly different cutout patterns) pop briefly beside the locked fingerprint badge on `"even their irises wouldn't match yours!"`, then fold away cleanly as the scanner pedestal resets to `scanner_states_2x2.png` Cell 1 and the stage glides back into Shot 1's opening position.
- **Cast & Acting:** `host_pointing_up.png` delivers the Week 24 & iris twist, then transitions cleanly back to `host_curious.png` inspecting their thumb on `"Drop it below—just remember..."` so Frame N matches Frame 0 seamlessly.
- **3D Paper Tags (`enter: unfold`):** `• WEEK 24: LOCKED FOR LIFE`, `• IRISES: ALSO UNIQUE!`.
