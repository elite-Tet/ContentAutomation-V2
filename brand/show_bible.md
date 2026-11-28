# Channel 2 — Show Bible & Script Architecture

Channel 2 is **NOT** a clone of Channel 1 (*Curious_Fright*). Where Channel 1 uses an overconfident cartoon experimenter doing slapstick trials, Channel 2 is **tactile, miniature-theater storytelling**: atmospheric, crisp, smart, and visual-first.

---

## 1. Signature Voice & Tone
- **Storyteller, not lecturer:** Sounds like a sharp friend leaning across a wooden table saying, *"Wait until you hear how this actually worked."*
- **Grounded & cinematic:** Let strange facts, ironies, and human ambition create the humor and tension — never forced cartoon gags.
- **Concrete imagery:** Replace abstractions (*"the economy collapsed"*) with physical paper miniatures (*"a single ledger page tears in half, and a stack of gold coins topples off the desk"*).
- **Strict accuracy:** Real dates, real mechanisms, sourced facts in `idea.md`. Dramatized visual metaphors are never presented as fabricated historical quotes.

---

## 2. Short-Form Formula (9:16 — 45 to 75 seconds, Seamless Loop)

| Beat | Window | Purpose | Visual Direction |
|---|---|---|---|
| **1. Pattern-Interrupt Hook** | 0–4 s | Drop straight into a paradox, bizarre real detail, or high-stakes moment. Never *"Have you ever wondered..."* | Dramatic close-up in the 3D diorama; quick push-in or reveal light turning on. |
| **2. The Illusion** | 5–14 s | Show what everyone *assumes* happens (or the seemingly harmless starting point). | Wide establishing frame of the miniature set; calm lighting. |
| **3. Escalating Proof (2–3 beats)** | 15–42 s | Unfold the hidden mechanism or chain of events. Something changes every **2.5–4 s**. | Camera moves through 2–3 stations or zooms into cut-away paper diagrams, counters, or props. |
| **4. The Zoom-Out Twist** | 43–58 s | The reframe that flips the opening premise on its head. Pause `0.35–0.45 s` right before the reveal word. | Lighting color shift (e.g., midnight blue → warm amber), riser → crisp impact sound. |
| **5. Resonant Payoff + Loop** | 59–72 s | One memorable takeaway + ONE natural comment question (never beg for likes) + half-sentence trail straight into line 1. | Camera returns to frame 1's exact pose & lighting (`seam < 3.0`). |

---

## 3. Long-Form Formula (16:9 — 6 to 12 minutes, Chaptered)
- **Cold Open (0:00–0:25):** Cinematic teaser of the central mystery/turning point — no channel intro bumper.
- **5–7 Escalating Chapters:** Each chapter (60–110 s) follows its own mini-arc (*setup → tension → visual mechanism/evidence → turning point*) and ends on an open question that pulls straight into the next chapter's 3D set.
- **Mid-Video Teaser CTA (once, ~40–50% mark):** One natural sentence after delivering real value (*"And what happened next completely broke the system — if you're enjoying this miniature breakdown, subscribe so you don't miss part two."*).
- **Built-in Shorts Extraction (`clips:`):** Tag 2–4 self-contained 45–65 s story peaks in `episode.yaml` so `engine.cli ... repurpose` automatically exports 9:16 vertical shorts from the exact same 3D world.
- **End Card (final 10 s, NO loop):** Calm diorama hold with visual space on the right half for YouTube end-screen video cards + one thoughtful comment question.

---

## 4. Three Supported Narrative Modes
Specify `mode:` in `idea.md`:
1. **`cinematic_mini_doc` (Default):** Hidden history, business/biography turning points, psychology, and unseen real-world systems.
2. **`what_if`:** Extreme thought experiments & visual scale comparisons (*Minute 1 → Day 1 → Year 100*) with live 3D gauges/counters.
3. **`ensemble`:** Character-driven stories with 2–3 rotating paper-cut personas and snappy micro-dialogues (max 4 short spoken lines per short, distinct voice per character).

---

## 5. Multi-Platform Engagement Rules
- **One comment trigger per video** (question, myth-check, or "what would you have done?" dilemma) — repeated as the pinned comment in `publish/publish.md`.
- **Mute-readable:** Every key number, cause, and contrast must be legible without sound via animated paper tags, props, and safe-zone captions.
- **Zero clutter:** Max 3 paper labels on screen at once; never place text over a character's face or outside the universal vertical safe zone (`x: 6%–84%`, `y: 13%–75%`).
