# What If the Internet Went Dark for Exactly 24 Hours?

- **Format:** short (9:16, 1080×1920, target 60–66 s, `loop: true`)
- **Mode:** cinematic_mini_doc — "Hidden Mechanics" what-if

## Concept
At midnight every router on Earth goes quiet for exactly one day. We follow the clock hour by hour, and Maya (our Sample B everywoman) moves through a city that keeps working in odd ways: the lights stay on, GPS still finds you, but card readers, maps, office doors, airport boards, hospital records and restock orders all freeze. Every beat is grounded in something that really happened: the 2021 Facebook outage and the 2024 CrowdStrike crash. The twist is that switching it all back *on* is the dangerous part. Takeaway: a dark day won't end civilization, but it shows how much of it hangs on one invisible thread. The last line runs back into midnight, so the loop is seamless.

## Variation Tags (differ from last log entry: in_media_res / micro_to_macro / midnight_gold / study)
| Tag | Last episode | This episode |
|---|---|---|
| hook_type | in_media_res | **visual_countdown** |
| structure | micro_to_macro | **hour_by_hour_clock** (T+0 → T+24 timeline) |
| palette | midnight_gold | **dawn_teal_coral** (night teal → morning coral → dusk teal) |
| opening_set | study | **street** (night, router glow in shop windows) |
| ending_style | callback_loop | **clock_reset_loop** ("It's almost midnight…" → line 1) |

## 3 Hook Options (non-ragebait) — LOCKED: Hook B
- **A — Myth-Breaker:** "Switch off the whole internet for a day, and the lights stay on. Here's what actually breaks."
- **B — Visual Countdown ✅ CHOSEN by user (loop-ready):** "At midnight, every router on Earth goes quiet, for exactly twenty-four hours."
- **C — Real-Precedent Paradox:** "In 2021, Facebook vanished for six hours, and its own staff couldn't open their office doors."

## Verified Facts & Sources
1. **Facebook outage, 4 Oct 2021.** It lasted about 6 hours. A backbone maintenance command cut the data centers off from each other, the DNS servers withdrew their BGP routes, and FB/IG/WhatsApp disappeared from the internet. Staff badges and internal tools failed. Engineers had to go to the data centers in person, then bring servers back slowly because restarting them all at once means power swings of tens of megawatts per data center. Sources: Meta Engineering blog "More details about the October 4 outage" (engineering.fb.com, Oct 5 2021); Wikipedia "2021 Facebook outage"; Business Insider / TechTarget coverage.
2. **CrowdStrike crash, 19 Jul 2024.** A faulty Falcon update knocked out about **8.5 million** Windows devices (Microsoft's estimate). Airlines, hospitals and banks were hit, and flights were grounded worldwide. Sources: Microsoft blog (Jul 20 2024); Wikipedia "2024 CrowdStrike incident".
3. **Losses from the same crash.** Direct losses for US Fortune 500 companies (excluding Microsoft) were about **$5.4B**. Healthcare was hit hardest (about **$1.94B**), then banking (about $1.15B). Source: Parametrix impact report (Jul 2024), via Cybersecurity Dive.
4. **Visa volume.** Visa processed **234 billion** transactions in FY2024, about **640 million a day**. Source: Visa FY2024 Annual Report / 10-K (sec.gov).
5. **Email volume.** About **361.6 billion** emails are sent and received each day (2024). Source: Radicati Group Email Statistics Report, via Statista.
6. **GPS doesn't need the internet.** Receivers work out their position from satellite radio signals alone. Online map tiles and traffic data do need data. Source: GPS.gov "GPS Overview" (U.S. Space Force / NCO).
7. **Power grids mostly stay up.** Grid control (SCADA/EMS) runs mainly on private utility networks, not the public internet. We use the hedge "mostly" on purpose. Source: U.S. DOE / CISA energy-sector ICS guidance.
8. **Supermarkets restock just-in-time.** They depend on electronic orders and keep only a few days of stock on hand. Source: general supply-chain literature (e.g., FMI / UK Cabinet Office food-resilience reports). Stated qualitatively only, with no number.

> Accuracy guardrails: no invented costs for a "global 24 h outage". Every number comes from a real past event and is labeled as such.
