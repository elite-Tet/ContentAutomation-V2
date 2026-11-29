# Channel 2 Lessons (one concise line each, newest last, keep under 40 lines)

- Architecture: declarative world.yaml synced to voice time-refs; never hardcode raw Blender frame numbers.
- Speed & craft: render Blender 3D worlds at 15 fps into 30 fps masters; always pass --draft --stills storyboard gate first.
- Safe zones: keep all 9:16 captions, labels, and hero faces inside x=6%-84%, y=13%-75% so YouTube/TikTok/IG/FB UI never blocks them.
- Audio: stereo mix with X-panned SFX, voice center, mood-matched music ducked under speech, -14 LUFS / -1 dBTP master.
- Cleanup: always run `cleanup --apply` after final approval so Blender frame sequences never eat disk space.
- Multi-state art: NEVER stretch/flatten 1 prop PNG to fake melting/breaking; draw 2-3 sequential prop states + 3-4 character pose states chained via ref, and swap them via `show:` ranges.
- Token efficiency: Claude jobs read `brand/quick_brief.md` (~40 lines) on Sonnet; deterministic Python handles voice, Blender, QA, thumbnails, publish copy, and cleanup (0 tokens).
- Visual richness & camera: NEVER leave empty rooms or use only 2 props; match daytime lighting for daylight stories; keep camera near eye-level (z=0.2..2.2) for standing 2D cards (top-down only on tilt:-90 tabletop props); clamp y >= -9.8; use 16 EEVEE samples.
- Voice & captions: VoiceStudio default speed=1.15, gap=0.08 + internal dead-air compression; align captions with faster-whisper true per-word timestamps.
- Thumbnails: NEVER slice first 3 title words or add clunky generic subtitle bars; use punchy 2-3 word hooks from `publish/hooks.json` over brightened hero frames with top cinema scrim.
- Voice (2026-11-28 skyscraper ep): user wants a professional voice-actor read, clear and measured; use slower rate (-3%), wider gap (0.22), and slower per-line speed on deadpan beats.
- User feedback (2026-11-28): I'll. take hook b everything else seem good
- User feedback (2026-11-29): The voice sounds too asian can change it up a bit the R and stuff and it go to fast there pause it just goes on and on
- User feedback (2026-11-29): Use VoiceStudio `Our narrator`; make music & SFX clearly audible (normalized SFX + music_db -9 / duck -6.5); use Channel 1 layered glowing cutout poster thumbnails; model directing & dense 24-36 tile storyboards after Channel 1 `sky-blue-sunset` / `moon-phases` (`spark` -> `mosquito` era) with story-matched character movement only (never random running).
- User feedback (2026-11-29): Add playful engagement bait in scripts — expressive tone shifts (`WHAAT?!`), dry modern meme lines, subtle intentional miswording/slips that spark comments, and a comment question near the payoff.
- User feedback (2026-11-29): Prop synergy & curb placement — match camera perspective across all props in an episode (clean side-profile cars parked neatly curbside at y=2.6..3.0, NEVER floating mid-road; avoid flat cartoon starburst cards for light beams — use real 3D Blender `tubes:` + matching palettes).
- User feedback (2026-11-29): The voice is a bit too fast there no pause or room to breath
