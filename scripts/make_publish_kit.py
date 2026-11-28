#!/usr/bin/env python3
"""Generate A/B Thumbnails (2 variants matching Short 9:16 or Long 16:9) + Multi-Platform Publish Kit.

Outputs inside episodes/<slug>/publish/:
  - Short: thumb_A_9x16.jpg + thumb_B_9x16.jpg
  - Long:  thumb_A_16x9.jpg + thumb_B_16x9.jpg
  - publish.md & metadata.json:
      * YouTube A/B Title A & Title B (< 65 chars) + full Description (with chapters & sources) + Tags + Pinned Comment
      * TikTok short punchy title/caption + hashtags
      * Facebook short punchy title + share prompt + hashtags
      * Instagram Reels short caption + hashtags
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import spec as SP  # noqa: E402
from scripts import make_thumbnail as MT  # noqa: E402


def _fmt_ts(sec):
    s = max(0, int(round(sec)))
    return f'{s // 60}:{s % 60:02d}'


def _extract_sources(idea_path):
    if not idea_path.exists():
        return []
    txt = idea_path.read_text(encoding='utf-8', errors='ignore')
    sources = []
    in_src = False
    for line in txt.splitlines():
        if re.search(r'verified facts|sources', line, re.I):
            in_src = True
            continue
        if in_src and line.startswith('## '):
            break
        if in_src and line.strip().startswith(('-', '*', '•')):
            clean = line.strip().lstrip('-*• ').strip()
            if clean and clean != 'Fact 1 (Source)':
                sources.append(clean)
    return sources[:8]


def _pick_bg_frames(ep_dir):
    """Find up to 2 distinct clean frames (preferring Blender shots, else rendered scene frames or final video)."""
    frames = []
    bgr = ep_dir / 'bgr'
    if bgr.is_dir():
        for d in sorted(bgr.iterdir()):
            if d.is_dir() and not d.name.startswith('_'):
                pngs = sorted(d.glob('f_*.png'))
                if pngs:
                    frames.append(pngs[len(pngs) // 2])
    if len(frames) < 2:
        # Fallback: extract 2 clean moments from the rendered final MP4 via ffmpeg!
        pub = ep_dir / 'publish'
        mp4 = next((pub / c for c in ('final_short.mp4', 'final_long.mp4') if (pub / c).exists()), None)
        if mp4:
            import subprocess
            tmp_dir = ep_dir / 'previews'
            tmp_dir.mkdir(exist_ok=True)
            for idx, ts in enumerate(('1.2', '4.0'), 1):
                out_p = tmp_dir / f'_thumb_src_{idx}.png'
                subprocess.run(
                    ['ffmpeg', '-y', '-v', 'error', '-ss', ts, '-i', str(mp4), '-frames:v', '1', str(out_p)],
                    check=False,
                )
                if out_p.exists():
                    frames.append(out_p)
    if not frames:
        return None, None
    return str(frames[0]), str(frames[min(1, len(frames) - 1)])


def _short_hook_words(title, max_words=4):
    clean = re.sub(r'[^A-Za-z0-9\s\'-]', '', title).strip()
    words = clean.split()
    return ' '.join(words[:max_words]).upper() or 'HIDDEN MECHANICS'


def build_publish_kit(ep_dir, fmt_override=None, title_a='', title_b='', thumb_text_a='', thumb_text_b='',
                      tiktok_title='', fb_title='', pinned_q=''):
    ep_dir = Path(ep_dir).resolve()
    ep_yaml = ep_dir / 'episode.yaml'
    cfg = SP.read_yaml(str(ep_yaml)) if ep_yaml.exists() else {}
    fmt = fmt_override or cfg.get('format', 'short')
    is_short = (fmt == 'short')

    base_title = (cfg.get('title') or ep_dir.name).strip()
    lines = SP.lines_text(cfg) if cfg.get('lines') else []
    hook_line = lines[0] if lines else base_title
    timings_p = ep_dir / 'voice' / 'timings.json'
    timings = json.loads(timings_p.read_text(encoding='utf-8')) if timings_p.exists() else {}

    # Default smart A/B titles (can be overridden by metadata_override or Claude CLI)
    yt_title_a = (title_a or base_title)[:68]
    yt_title_b = (title_b or (f"The Real Reason Behind: {base_title}" if len(base_title) < 42 else f"Why {base_title}"))[:68]
    tk_short = (tiktok_title or base_title)[:60]
    fb_short = (fb_title or base_title)[:60]

    ta_txt = (thumb_text_a or _short_hook_words(yt_title_a, 3))
    tb_txt = (thumb_text_b or _short_hook_words(yt_title_b, 3))
    if tb_txt == ta_txt:
        tb_txt = 'THE REAL TWIST'

    pub_dir = ep_dir / 'publish'
    pub_dir.mkdir(parents=True, exist_ok=True)

    bg_a, bg_b = _pick_bg_frames(ep_dir)
    thumb_a_path, thumb_b_path = None, None
    if bg_a:
        thumb_a_path, thumb_b_path = MT.make_ab_pair(
            bg_a, bg_b,
            ta_txt, tb_txt,
            str(pub_dir),
            fmt=fmt,
            sub_a='WHAT REALLY HAPPENS',
            sub_b='THE HIDDEN SCIENCE',
        )

    # Chapters for Long-Form (from scenes + timings.json)
    chapters = []
    if not is_short and timings.get('lines') and cfg.get('scenes'):
        L = {ln['i']: ln for ln in timings['lines']}
        for idx, sc in enumerate(cfg['scenes']):
            l0 = (sc.get('lines') or [1])[0]
            t0 = 0.0 if idx == 0 else L.get(l0, {}).get('start', 0.0)
            label = sc.get('name', f'Chapter {idx + 1}').replace('_', ' ').title()
            chapters.append(f'{_fmt_ts(t0)} {label}')

    sources = _extract_sources(ep_dir / 'idea.md')
    hashtags_yt = ['#Shorts', '#Science', '#WhatIf'] if is_short else ['#Science', '#History', '#WhatIf']
    hashtags_tk = ['#whatif', '#scienceexplained', '#papercut', '#mindblown', '#historyfacts']
    hashtags_fb = ['#WhatIf', '#Science', '#History', '#Explained']
    question = pinned_q or 'What would you have guessed before the twist? Drop your answer below!'

    desc_parts = [
        hook_line,
        '',
        f"A miniature paper-cut breakdown exploring the real science and history behind {base_title}.",
    ]
    if chapters:
        desc_parts += ['', 'Chapters:'] + chapters
    if sources:
        desc_parts += ['', 'Sources & References:'] + [f'- {s}' for s in sources]
    desc_parts += ['', ' '.join(hashtags_yt)]
    yt_description = '\n'.join(desc_parts)

    meta = {
        'slug': ep_dir.name,
        'format': fmt,
        'thumbnails': {
            'orientation': 'vertical_9x16' if is_short else 'horizontal_16x9',
            'variant_A': os.path.relpath(thumb_a_path, ROOT) if thumb_a_path else None,
            'variant_B': os.path.relpath(thumb_b_path, ROOT) if thumb_b_path else None,
        },
        'youtube': {
            'title_A': yt_title_a,
            'title_B': yt_title_b,
            'description': yt_description,
            'hashtags': hashtags_yt,
            'tags': ['what if', 'science explained', 'history facts', 'paper cut animation', 'mini documentary', 'thought experiment'],
            'pinned_comment': question,
        },
        'tiktok': {
            'short_title': tk_short,
            'caption': f"{tk_short} {' '.join(hashtags_tk)}",
        },
        'facebook': {
            'short_title': fb_short,
            'caption': f"{fb_short}\n{question}\n{' '.join(hashtags_fb)}",
        },
        'instagram': {
            'caption': f"{tk_short}\n\n{question}\n{' '.join(hashtags_tk)}",
        },
    }

    (pub_dir / 'metadata.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')

    md = f"""# Multi-Platform Publish Kit — {base_title}

**Format:** {'9:16 Vertical Short' if is_short else '16:9 Horizontal Long-Form'}

---

## YouTube (A/B Testing Ready)
- **Thumbnail A ({'9:16' if is_short else '16:9'}):** `{os.path.basename(thumb_a_path) if thumb_a_path else 'n/a'}`
- **Thumbnail B ({'9:16' if is_short else '16:9'}):** `{os.path.basename(thumb_b_path) if thumb_b_path else 'n/a'}`
- **Title A (Curiosity):** `{yt_title_a}`
- **Title B (Myth-Flip / Twist):** `{yt_title_b}`

### YouTube Description
```text
{yt_description}
```

- **Pinned Comment:** {question}
- **Tags:** `{', '.join(meta['youtube']['tags'])}`

---

## TikTok (Short Title & Caption)
- **Short Title:** `{tk_short}`
```text
{meta['tiktok']['caption']}
```

---

## Facebook (Short Title & Caption)
- **Short Title:** `{fb_short}`
```text
{meta['facebook']['caption']}
```

---

## Instagram Reels
```text
{meta['instagram']['caption']}
```
"""
    (pub_dir / 'publish.md').write_text(md, encoding='utf-8')
    print(f'publish_kit: wrote {pub_dir / "publish.md"} + metadata.json + A/B thumbnails ({fmt})')
    return meta


def main():
    ap = argparse.ArgumentParser(description='Generate A/B thumbnails + YouTube/TikTok/Facebook/IG publish kit.')
    ap.add_argument('episode_dir', help='Path to episodes/<slug>')
    ap.add_argument('--format', choices=['short', 'long'], default=None)
    ap.add_argument('--title-a', default='')
    ap.add_argument('--title-b', default='')
    ap.add_argument('--thumb-a', default='')
    ap.add_argument('--thumb-b', default='')
    ap.add_argument('--tiktok-title', default='')
    ap.add_argument('--fb-title', default='')
    ap.add_argument('--question', default='')
    args = ap.parse_args()
    build_publish_kit(
        args.episode_dir,
        fmt_override=args.format,
        title_a=args.title_a,
        title_b=args.title_b,
        thumb_text_a=args.thumb_a,
        thumb_text_b=args.thumb_b,
        tiktok_title=args.tiktok_title,
        fb_title=args.fb_title,
        pinned_q=args.question,
    )


if __name__ == '__main__':
    main()
