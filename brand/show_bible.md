# Channel 2 — Show Bible & Script Architecture

**Niche:** What-If Thought Experiments, Real Science & History — with light, dry modern humor where it lands naturally.  
**Visual Identity:** **Midnight Gold** miniature paper-cut cinema (deep navy `#161B2E`, burnished gold `#E9A825`, warm parchment `#F4ECD8`, crimson `#C83E3B`).  
**Voice:** Your own locally cloned voice in **VoiceStudio** (`provider: voicestudio`).  
**Cast Style:** **Hybrid Rotating Cast + Visual Metaphors** — real historical figures or everyday silhouettes appear when a story calls for them, blended with bold paper-cut diagrams, scales, counters, and symbolic miniatures. **No fixed slapstick mascot.**

---

## 1. Signature Voice & Tone
- **Curious, sharp, slightly witty:** Sounds like a smart friend exploring a wild *"What if...?"* over coffee — grounded in real physics/science, enriched by a surprising historical parallel, and punctuated by a light, relatable nod to modern life or recent events (never forced, never cringe, never mean-spirited).
- **Show, don't lecture:** Every scientific law or historical scale gets a physical 3D miniature prop (a tipping brass scale, a cracking paper globe, a glowing timeline counter, a tiny silhouette beside a towering object).
- **Strict accuracy:** Real science, real historical dates/people, sourced in `idea.md`. Clearly distinguish thought-experiment extrapolation from established fact.

---

## 2. Anti-Repetition & Smart Bait Rules (Mandatory)
- Always check `brand/memory/episode_log.yaml` and `brand/hook_playbook.md` before scripting.
- **Never repeat** the same `hook_type`, `structure`, `opening_set`, or `palette` two episodes in a row.
- **Smart Bait Only:** Open with an honest, intriguing paradox, scale shock, or "What if..." tension — **never** cheap ragebait or fake clickbait.

---

## 3. Short-Form Formula (9:16 — 50 to 75 seconds)
Rotate across the 5 structures in `brand/hook_playbook.md` (`timeline_zoom`, `mystery_unfold`, `domino_chain`, `two_sides_clash`, `micro_to_macro`). Core rhythm:
1. **0–4 s — Smart Bait Hook:** Drop straight into the *What-If* premise, impossible detail, or scale shock.
2. **5–18 s — Grounded Setup / Historical Spark:** Anchor the premise in a real object, law of nature, or quick historical moment (*"Back in 1899, someone actually tried a smaller version of this..."*).
3. **19–45 s — Escalating Science & Visual Proof:** Step through the real physics/consequences (something changes visually every **2.5–4 s** — camera push, cutaway diagram, live counter, silhouette comparison).
4. **46–60 s — The Zoom-Out Twist + Light Modern Wink:** Flip the expectation with a dry, relatable modern-day comparison or ironic twist.
5. **61–72 s — Memorable Payoff + Engagement Trigger:** One crisp takeaway + ONE natural comment question + seamless loop into line 1 (or clean mic-drop ending for variety).

---

## 4. Long-Form Formula (16:9 — 6 to 12 minutes, Chaptered)
- **Cold Open (0:00–0:25):** Drop straight into the wild peak of the *What-If* or historical turning point — zero channel intro bumper.
- **5–7 Escalating Chapters:** Mix thought-experiment stages (*Minute 1 → Day 1 → Year 100*) with real historical case studies and science breakdowns. Each chapter ends on an open question that pulls into the next 3D diorama.
- **Mid-Video Teaser CTA (once, ~45% mark):** One brief, natural line after delivering real value.
- **Built-in Shorts (`clips:`):** Tag 2–4 self-contained 45–65 s highlights in `episode.yaml` for automatic 9:16 repurposing via `engine.cli ... repurpose`.
- **End Card (final 10 s, NO loop):** Calm diorama hold with space on the right half for YouTube end-screen cards + one comment question.

---

## 5. Multi-Platform Safe Zones & Polish
- Universal vertical safe zone (`x: 6%–84%`, `y: 13%–75%`) enforced by `engine/qa.py` so YouTube Shorts, TikTok, Instagram Reels, and Facebook Reels UI never covers captions, tags, or key subjects.
- Always pass `brand/proof_checklist.md` before every gate (including `test5s` 5-second motion + voice preview before full 1080p Blender render).
