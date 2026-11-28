# Channel 2 Tested Voices

| Provider | Voice ID | Rate / Instruct | Role & Notes |
|---|---|---|---|
| `voicestudio` | `fright` (`e8a647be`) | `speed: 1.0`, `--instruct` | User's own locally cloned voice in VoiceStudio 0.5.8 (zero cloud cost, Apple Silicon Metal). Record a dedicated `channel2_host` reference clip when ready for a distinct Channel 2 tone. |
| `voicestudio` | `Demo Voice` (`demo0001`) | `speed: 1.0`, `--instruct` | Bundled warm low cinematic VoiceStudio demo voice (great for offline testing). |
| `edge` | `en-US-BrianNeural` | `+4%` / `+0Hz` | Free cloud fallback — warm, cinematic, grounded (distinct from Channel 1's Ryan & Andrew) |
| `edge` | `en-US-AvaNeural` | `+2%` / `+0Hz` | Secondary / female narrator & dialogue voice — crisp, natural |
| `edge` | `en-GB-ThomasNeural` | `+0%` / `-2Hz` | Period / archival historical character voice |
| `elevenlabs` | *(set in `.env`)* | native | Optional premium upgrade; auto-aligned via `faster-whisper` |
| `openai` | `onyx` / `alloy` | native | Optional API upgrade; auto-aligned via `faster-whisper` |
| `gemini` | `Kore` / `Charon` | native | Optional Gemini TTS upgrade; auto-aligned via `faster-whisper` |
