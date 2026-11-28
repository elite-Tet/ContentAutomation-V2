# Channel 2 Lessons (one concise line each, newest last, keep under 40 lines)

- Architecture: declarative world.yaml synced to voice time-refs; never hardcode raw Blender frame numbers.
- Speed & craft: render Blender 3D worlds at 15 fps into 30 fps masters; always pass --draft --stills storyboard gate first.
- Safe zones: keep all 9:16 captions, labels, and hero faces inside x=6%-84%, y=13%-75% so YouTube/TikTok/IG/FB UI never blocks them.
- Audio: stereo mix with X-panned SFX, voice center, mood-matched music ducked under speech, -14 LUFS / -1 dBTP master.
- Cleanup: always run `cleanup --apply` after final approval so Blender frame sequences never eat disk space.
- Multi-state art: NEVER stretch/flatten 1 prop PNG to fake melting/breaking; draw 2-3 sequential prop states + 3-4 character pose states chained via ref, and swap them via `show:` ranges.
- Token efficiency: Claude jobs read `brand/quick_brief.md` (~40 lines) on Sonnet; deterministic Python handles voice, Blender, QA, thumbnails, publish copy, and cleanup (0 tokens).
- Voice (2026-11-28 skyscraper ep): user wants a professional voice-actor read, clear and measured; use slower rate (-3%), wider gap (0.22), and slower per-line speed on deadpan beats.
