#!/bin/bash
# One-shot setup & self-test for Video_channel2. Run from project root: bash setup.sh
set -e
cd "$(dirname "$0")"

ok()  { echo "  [ok] $*"; }
warn(){ echo "  [--] $*"; }
bad() { echo "  [!!] $*"; FAIL=1; }

echo "== System tools"
command -v ffmpeg  >/dev/null && ok "ffmpeg $(ffmpeg -version | head -1 | awk '{print $3}')" || bad "ffmpeg missing (brew install ffmpeg)"
command -v ffprobe >/dev/null && ok "ffprobe found" || bad "ffprobe missing"

BLENDER_BIN="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ -x "$BLENDER_BIN" ]; then
  ok "Blender $($BLENDER_BIN --version | head -1)"
elif command -v blender >/dev/null; then
  BLENDER_BIN="$(command -v blender)"
  ok "Blender $($BLENDER_BIN --version | head -1)"
else
  bad "Blender missing (install Blender.app or brew install --cask blender)"
fi

PY=$(command -v python3.14 || command -v python3.13 || command -v python3.12 || command -v python3.11 || command -v python3)
$PY -c 'import sys; assert sys.version_info >= (3, 11)' && ok "Python $($PY --version)" || bad "Need Python 3.11+"

echo "== Python venv"
[ -d .venv ] || $PY -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt && ok "Core packages installed" || bad "pip install failed"

echo "== Fonts & SFX"
ls assets/fonts/*.ttf >/dev/null 2>&1 && ok "Fonts: $(ls assets/fonts/*.ttf | wc -l | tr -d ' ') files" || warn "No bundled fonts in assets/fonts/"
ls assets/sfx/lib/*.mp3 >/dev/null 2>&1 && ok "SFX library: $(ls assets/sfx/lib/*.mp3 | wc -l | tr -d ' ') clips" || warn "No SFX clips in assets/sfx/lib/"

echo "== Engine smoke test (2D paper frame + stereo SFX)"
.venv/bin/python - <<'PY' || FAIL=1
import sys; sys.path.insert(0, '.')
from engine.paper import Frame
from engine import sfx
fr = Frame(1080, 1920, 'parchment', unit=1.5)
fr.banner(360, 420, 'CHANNEL 2 READY', color='amber')
fr.tag(360, 560, 'PAPER-CUT 3D ENGINE')
fr.finish().save('/tmp/channel2_setup_test.png')
w = sfx.make('pop')
assert len(w) > 100
print('  [ok] 2D frame -> /tmp/channel2_setup_test.png & synth SFX OK')
PY

echo "== Voice test (edge-tts, requires internet)"
.venv/bin/python - <<'PY' || warn "edge-tts check failed (offline or network blocked in sandbox)"
import asyncio, edge_tts
async def go():
    await edge_tts.Communicate('Channel two studio is ready.', 'en-US-BrianNeural', rate='+4%', pitch='+0Hz').save('/tmp/channel2_setup_voice.mp3')
asyncio.run(go())
print('  [ok] edge-tts -> /tmp/channel2_setup_voice.mp3')
PY

[ -z "$FAIL" ] && echo "== ALL GOOD" || { echo "== SOME CHECKS FAILED"; exit 1; }
