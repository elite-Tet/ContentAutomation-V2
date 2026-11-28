#!/usr/bin/env python3
"""Standalone Telegram Bot for Channel 2 (100% isolated from Channel 1's ~/.hermes/).

Usage:
  .venv/bin/python scripts/tg_bot.py --init-chat   # Auto-detect TELEGRAM_CHAT_ID from /start and save to .env
  .venv/bin/python scripts/tg_bot.py run           # Start long-polling bot daemon
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / '.env'
PY = str(ROOT / '.venv' / 'bin' / 'python')

sys.path.insert(0, str(ROOT))
from engine import load_env  # noqa: E402

load_env(str(ENV_PATH))


def _token():
    t = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    if not t:
        raise RuntimeError('TELEGRAM_BOT_TOKEN is empty in .env')
    return t


def _chat_id():
    return os.environ.get('TELEGRAM_CHAT_ID', '').strip()


def _api(method, params=None, timeout=35):
    url = f'https://api.telegram.org/bot{_token()}/{method}'
    data = urllib.parse.urlencode(params or {}).encode('utf-8') if params else None
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def send_msg(chat_id, text, buttons=None):
    params = {'chat_id': str(chat_id), 'text': text[:4000]}
    if buttons:
        params['reply_markup'] = json.dumps({'inline_keyboard': buttons})
    return _api('sendMessage', params)


def _save_chat_id(cid):
    txt = ENV_PATH.read_text(encoding='utf-8') if ENV_PATH.exists() else ''
    if re.search(r'^TELEGRAM_CHAT_ID=.*$', txt, re.M):
        txt = re.sub(r'^TELEGRAM_CHAT_ID=.*$', f'TELEGRAM_CHAT_ID={cid}', txt, flags=re.M)
    else:
        txt = txt.rstrip() + f'\nTELEGRAM_CHAT_ID={cid}\n'
    ENV_PATH.write_text(txt, encoding='utf-8')
    os.environ['TELEGRAM_CHAT_ID'] = str(cid)


def init_chat():
    res = _api('getUpdates', {'limit': 20})
    updates = res.get('result') or []
    cid = None
    uname = ''
    for u in reversed(updates):
        msg = u.get('message') or (u.get('callback_query') or {}).get('message') or {}
        chat = msg.get('chat') or {}
        if chat.get('id'):
            cid = str(chat['id'])
            uname = chat.get('username') or chat.get('first_name') or ''
            break
    if not cid:
        print('No messages found yet. Open your bot in Telegram, send /start, and re-run --init-chat.')
        return 1
    _save_chat_id(cid)
    send_msg(
        cid,
        '✅ Channel 2 Studio Bot connected!\n\n'
        'Commands:\n'
        '• /doctor — check FFmpeg, Blender & VoiceStudio\n'
        '• /list — list episodes\n'
        '• /new <topic> — scaffold a new 9:16 Short\n'
        '• /new long <topic> — scaffold a new 16:9 Long video\n'
        '• /gate3 <slug> — VoiceStudio + draft 3D storyboard + 5s test\n'
        '• /render <slug> — full 1080p render + stereo mix + thumbnails\n'
        '• /cleanup <slug> — move heavy Blender frames to Trash',
    )
    print(f'Saved TELEGRAM_CHAT_ID={cid} ({uname}) to .env and sent confirmation to Telegram.')
    return 0


def _run_bg(chat_id, label, cmd, done_buttons=None):
    def worker():
        try:
            r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=3600)
            tail = (r.stdout + '\n' + r.stderr).strip()[-1500:]
            if r.returncode == 0:
                send_msg(chat_id, f'✅ {label} finished:\n{tail}', buttons=done_buttons)
            else:
                send_msg(chat_id, f'❌ {label} failed (exit {r.returncode}):\n{tail}')
        except Exception as e:
            send_msg(chat_id, f'❌ {label} error: {e}')
    threading.Thread(target=worker, daemon=True).start()


def handle_text(chat_id, text):
    parts = text.strip().split()
    if not parts:
        return
    cmd = parts[0].lower().split('@')[0]
    rest = text.strip()[len(parts[0]):].strip()

    if cmd in ('/start', '/help'):
        send_msg(
            chat_id,
            'Channel 2 Studio Bot ready.\n'
            '/doctor · /list · /new <topic> · /new long <topic> · /gate3 <slug> · /render <slug> · /cleanup <slug>',
        )
    elif cmd == '/doctor':
        _run_bg(chat_id, 'Doctor check', [PY, 'scripts/pipeline.py', 'doctor'])
    elif cmd == '/list':
        eps = sorted((ROOT / 'episodes').iterdir(), reverse=True) if (ROOT / 'episodes').exists() else []
        names = [p.name for p in eps if p.is_dir()][:12]
        send_msg(chat_id, 'Recent episodes:\n' + ('\n'.join(f'• {n}' for n in names) if names else '(none)'))
    elif cmd == '/new':
        if not rest:
            send_msg(chat_id, 'Usage: /new <topic>  or  /new long <topic>')
            return
        fmt = 'short'
        topic = rest
        if rest.lower().startswith('long '):
            fmt = 'long'
            topic = rest[5:].strip()
        _run_bg(chat_id, f'Scaffold ({fmt})', [PY, 'scripts/new_episode.py', topic, '--format', fmt])
    elif cmd == '/gate3':
        if not rest:
            send_msg(chat_id, 'Usage: /gate3 <episode-slug>')
            return
        slug = rest.split()[0]
        send_msg(chat_id, f'🎬 [{slug}] Running Gate 3 (VoiceStudio + draft 3D storyboard + safe zones + 5s test)...')
        btns = [[{'text': '🚀 Render Full 1080p', 'callback_data': f'ch2:render:{slug}'}]]
        _run_bg(chat_id, f'Gate 3 ({slug})', [PY, 'scripts/pipeline.py', 'gate3-prep', slug], done_buttons=btns)
    elif cmd == '/render':
        if not rest:
            send_msg(chat_id, 'Usage: /render <episode-slug>')
            return
        slug = rest.split()[0]
        send_msg(chat_id, f'🎥 [{slug}] Rendering full 1080p 3D world + stereo master...')
        btns = [[{'text': '🧹 Keep & Cleanup bgr/', 'callback_data': f'ch2:cleanup:{slug}'}]]
        _run_bg(chat_id, f'Final Render ({slug})', [PY, 'scripts/pipeline.py', 'render-final', slug], done_buttons=btns)
    elif cmd == '/cleanup':
        if not rest:
            send_msg(chat_id, 'Usage: /cleanup <episode-slug>')
            return
        slug = rest.split()[0]
        _run_bg(chat_id, f'Cleanup ({slug})', [PY, '-m', 'engine.cli', f'episodes/{slug}/episode.yaml', 'cleanup', '--apply'])
    else:
        send_msg(chat_id, 'Unknown command. Send /help for available commands.')


def run_bot():
    owner = _chat_id()
    if not owner:
        print('TELEGRAM_CHAT_ID not set. Run --init-chat first.')
        return 1
    print(f'Channel 2 Telegram bot listening (owner={owner})...')
    offset = 0
    while True:
        try:
            res = _api('getUpdates', {'offset': offset, 'timeout': 25}, timeout=35)
            for u in res.get('result') or []:
                offset = u['update_id'] + 1
                if 'message' in u:
                    msg = u['message']
                    cid = str((msg.get('chat') or {}).get('id', ''))
                    if cid != owner:
                        continue
                    if msg.get('text'):
                        handle_text(cid, msg['text'])
                elif 'callback_query' in u:
                    cq = u['callback_query']
                    cid = str(((cq.get('message') or {}).get('chat') or {}).get('id', ''))
                    if cid != owner:
                        continue
                    _api('answerCallbackQuery', {'callback_query_id': cq['id']})
                    data = cq.get('data') or ''
                    if data.startswith('ch2:render:'):
                        handle_text(cid, '/render ' + data.split(':', 2)[2])
                    elif data.startswith('ch2:cleanup:'):
                        handle_text(cid, '/cleanup ' + data.split(':', 2)[2])
        except KeyboardInterrupt:
            print('Stopped.')
            return 0
        except Exception as e:
            print(f'[warn] poll error: {e}')
            time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description='Channel 2 standalone Telegram bot')
    ap.add_argument('--init-chat', action='store_true')
    ap.add_argument('cmd', nargs='?', choices=['run'])
    args = ap.parse_args()
    if args.init_chat:
        return init_chat()
    if args.cmd == 'run':
        return run_bot()
    ap.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(main())
