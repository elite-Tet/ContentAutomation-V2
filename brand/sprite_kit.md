# Channel 2 — Narrator Sprite Kit (8-frame stop-motion cycles)

Adapted from the Master Blueprint, Stage 2 (sprite kit) and Stage 3 (animation rules). The narrator's kit is drawn
**once**, saved to `assets/cast/host/`, and reused in every episode, so he never drifts and we don't pay for new art
each time. Episodes only add extra action sheets the story needs (`art/char_<action>.png`, grid `4x2`).

Build or refresh the kit (Gemini, one sheet per request, then auto-cut into frames):
```bash
.venv/bin/python scripts/pipeline.py host-kit
```
The sheet requests live in `assets/cast/host/kit.json`. Delete a sheet's `_f*_nobg.png` frames to redraw only that sheet.

## A. Character lock (paste VERBATIM into every sheet request)
```text
CHARACTER LOCK — "the Narrator": curious young-adult science storyteller, organic human proportions ~6.5 heads tall,
slim build. Oval face, warm peach skin, bold natural dark-brown brows, friendly hazel eyes, small straight nose,
subtle warm smile. Tidy tousled dark-brown layered paper hair with a soft side fringe. Delicate ROUND
tortoiseshell-brown glasses. Warm terracotta (#C8643C) matte-cardstock blazer with notched lapels and two flap
pockets, over a cream (#EFE3CC) knit-texture crew-neck sweater. Slate-navy (#2E3A55) straight trousers. Brown
(#6B4430) lace-up paper boots. No hat, no bag, no jewellery unless the sheet asks for it. Style: theatrical miniature
diorama paper-cut — stacked matte cardstock layers, crisp hand-cut edges, soft micro-shadows between layers, paper
fibre grain. NO black ink outlines, NO glossy 3D, NOT chibi.
```

## B. Background colour
**Flat cyan `#00C8E8`.** None of the narrator's colours (terracotta, cream, navy, brown, peach skin, tortoiseshell)
are near cyan, so background removal never eats the jacket, trousers or glasses. Never green or magenta.
Props keep `#808080` grey unless the prop itself is grey.

## C. Master prompt for the image AI (send first, attach `assets/cast/host/host_ref.png`)
Use the narrator's own picture (`host_ref.png`) as the reference, NOT `style_ref.png`: that is a different character,
and Gemini blends the two (lighter hair, no glasses).
```text
You will draw animation SPRITE SHEETS of one character for a stop-motion video. Follow every rule on every sheet:
- Grid: 4 columns x 2 rows = 8 equal cells. Landscape sheet.
- Background: ONE flat solid colour #00C8E8 filling every cell. No floor, no shadows, no text, labels, numbers,
  borders or cell lines.
- Same character size in every cell. Feet on the same invisible ground line in every cell. Centred, equal margins.
  Nothing crosses a cell edge. Full body always visible (head to boots).
- Each sheet is a LOOP: frame 8 leads smoothly back to frame 1. Read order: left to right, top row then bottom row.
- Clear, slightly exaggerated pose changes between frames (stop-motion feel, 8 drawings per second). Every frame
  must look visibly different from its neighbours; in walk/run cycles the legs must cross and pass each other.
- Opposite arm and leg swing (left leg forward = right arm forward).
- Character must match the CHARACTER LOCK exactly in every cell.
- Make ONE sheet per request, then wait for the next request.
Reply "ready".
```

## D. Sheet requests (one at a time; each = CHARACTER LOCK + the line below)
| # | File (`assets/cast/host/`) | Request |
|---|---|---|
| 1 | `host_turnaround.png` | Neutral standing pose, 8 views: front, front-3/4 right, side right, back-3/4 right, back, back-3/4 left, side left, front-3/4 left. |
| 2 | `host_walk_side.png` | Walk cycle, side view facing RIGHT. Natural relaxed everyday walk, small movements: never a lunge, kneel, march or high knee. F1 CONTACT: right heel just touching down in front, left toe behind, legs apart, left arm forward. F2 DOWN: right foot flat, knees softly bent, body dips only slightly. F3 PASSING: left foot swings past the right ankle, left foot only a few centimetres off the ground, legs close together, arms near the sides. F4 UP: body slightly highest on a straight right leg, left foot reaching forward. F5-F8: the same four poses mirrored with the LEFT leg leading (F5 contact, F6 down, F7 passing, F8 up). |
| 3 | `host_walk_front.png` | Walk cycle toward the camera (front view), slight shoulder sway. Natural relaxed everyday walk, small movements: never a lunge, kneel, march or high knee. F1 CONTACT: right heel just touching down in front, left toe behind, legs apart, left arm forward. F2 DOWN: right foot flat, knees softly bent, body dips only slightly. F3 PASSING: left foot swings past the right ankle, left foot only a few centimetres off the ground, legs close together, arms near the sides. F4 UP: body slightly highest on a straight right leg, left foot reaching forward. F5-F8: the same four poses mirrored with the LEFT leg leading (F5 contact, F6 down, F7 passing, F8 up). |
| 4 | `host_walk_back.png` | Walk cycle away from the camera (back view, we see his back and the back of his head). Natural relaxed everyday walk, small movements: never a lunge, kneel, march or high knee. F1 CONTACT: right heel just touching down in front, left toe behind, legs apart, left arm forward. F2 DOWN: right foot flat, knees softly bent, body dips only slightly. F3 PASSING: left foot swings past the right ankle, left foot only a few centimetres off the ground, legs close together, arms near the sides. F4 UP: body slightly highest on a straight right leg, left foot reaching forward. F5-F8: the same four poses mirrored with the LEFT leg leading (F5 contact, F6 down, F7 passing, F8 up). |
| 5 | `host_idle_talk.png` | Talking/idle loop facing 3/4 front: breathe in, breathe out, open palms, point up, point to the side, hand on chin thinking, shrug, emphatic two-hand gesture. |
| 6 | `host_reactions.png` | Reactions (full body in every cell, never a close-up): surprised jaw-drop, brake/stop pose, crouch (anticipation), small jump, land, wave, nod, deadpan facepalm. |
| 7 | `host_turn.png` | Turn while moving: front, 3/4, side, back, skid-stop, look-back over shoulder, push-off, first step. |
| 8 | `host_run_side.png` | Run cycle, side view facing RIGHT (only if a story needs running), leaning forward, arms bent 90 degrees. F1 CONTACT, F2 DOWN (deep knee bend), F3 PASSING (back leg tucked high), F4 UP (both feet off the ground, flight), F5-F8 the same mirrored with the other leg. |

Left-facing motion = the engine flips the right-facing sheet. Extra story actions (e.g. carrying a backpack,
climbing) go in the episode's `art/cast.json` as `char_<action>.png` with `"grid": "4x2"` and the same lock.

## E. Fix prompt (when a sheet drifts)
Walk/run sheets get this automatically: `kit.json` carries a `refine` prompt that the pipeline sends in the SAME
Gemini chat right after the first draw. Gemini rarely nails an 8-pose cycle from scratch (crouches, backward kicks,
a frame facing the wrong way) but reliably fixes its own sheet when told exactly what is wrong.
```text
Redraw this sheet. Problems: [drifted face/outfit | sizes differ between cells | feet not on one ground line |
something crosses a cell edge | background not flat #00C8E8]. Keep the CHARACTER LOCK exactly, same character size
in all 8 cells, feet on one shared ground line, 4x2 grid, flat #00C8E8 background, nothing else changed.
```

## F. Cleanup (automatic)
`scripts/cut_sheet.py --grid 4x2` removes the background, cuts 8 frames, scales mild size drift back to the
median, and bottom-aligns every frame on one shared canvas so the feet line up. Check `assets/cast/host/*_f1_nobg.png`
… `_f8_nobg.png` once by eye; redo a sheet with the fix prompt if a frame is broken.

## G. How the engine animates the kit (Stage 3 rules, already built in)
- Flipbook, never sliding: frames advance by **distance walked** (stride-locked), so feet never skate.
- Rates: walk 8 fps, run 10 fps (stride-locked), composited into the 30 fps master. Idle/talk/reaction sheets are 8
  different gestures, so each is held ~1.7 s (new pose every < 2 s). Current `reactions` frames (pose_idx 0-6): brake,
  crouch, jump, land, wave, thinking/nod, facepalm (the surprised close-up was dropped).
- Direction picks the set: toward camera = `walk_front`, away = `walk_back`, sideways = `walk_side` (auto-flipped).
- Billboard faces the camera, soft contact shadow scales with him, sprite is tinted by the scene light.
- Depth scaling is real perspective: he is a true 1.70 m card in a metre-scale world.
- Ink outline is baked around every frame at stage time (`engine/three_runner._bake_ink`).
- Any character card automatically gets the kit's sets; give it a `path:` to make him walk. A keyframe's `action`
  starts AT that keyframe; any segment where he moves always plays the walk/run cycle:
```yaml
cards:
  - id: char_narrator
    png: art/char_curious_nobg.png        # pose used while standing without a path action
    h: 1.70
    show: ["start", "end"]
    path:
      - {at: "1",        pos: [-1.2, 0.0, 1.0], action: idle_talk}
      - {at: "3",        pos: [-1.2, 0.0, 1.0], action: walk}       # starts walking at line 3
      - {at: "3$",       pos: [ 0.6, 0.0, -0.4], action: idle_talk} # arrives by end of line 3, talks
      - {at: "5:redwood", pos: [ 0.6, 0.0, -0.4], action: reactions, pose_idx: 0}  # surprised on the word
```
