"""Word-by-word kinetic burned-in captions with platform safe-zone defaults."""
import re

from . import load_channel
from .paper import ease_out_back, font, prog

BASE_STYLE = dict(
    max_words=2,
    size=62,
    color='paper',
    hi='amber',
    stroke='ink',
    stroke_w=7,
    y=0.87,
    y_vertical=0.69,
    upper=True,
    linger=0.14,
    anim=True,
)

PRESETS = {
    'short': dict(max_words=2, size=62, color='paper', hi='amber', stroke='ink', stroke_w=7,
                  y_vertical=0.69, upper=True, linger=0.14, anim=True),
    'long': dict(max_words=5, size=46, color='paper', hi='amber', stroke='ink', stroke_w=6,
                 y=0.87, upper=False, linger=0.25, anim=True),
    'one': dict(max_words=1, size=74, color='white', hi='amber', stroke='ink', stroke_w=7,
                y_vertical=0.68, upper=True, linger=0.10, anim=False),
    'minimal': dict(max_words=3, size=50, color='paper', hi='yellow', stroke='ink', stroke_w=5,
                    y_vertical=0.70, y=0.88, upper=False, linger=0.18, anim=True),
}


def resolve_style(fmt='short', override=None):
    ch = load_channel().get('captions') or {}
    st = dict(BASE_STYLE)
    st.update(PRESETS.get(fmt, {}))
    st.update(ch.get(fmt) or {})
    if isinstance(override, str):
        st.update(PRESETS.get(override, {}))
    elif isinstance(override, dict):
        if 'preset' in override:
            st.update(PRESETS.get(override['preset'], {}))
        st.update({k: v for k, v in override.items() if k != 'preset'})
    return st


def _clean(w):
    return re.sub(r"[^\w'’!?%,$€£+-]", '', w).strip(' ,')


def build_phrases(lines, max_words=2, max_gap=0.42, linger=0.14):
    phrases = []
    for ln in lines:
        cur = []
        words = ln.get('words') or []
        for i, wd in enumerate(words):
            cur.append(wd)
            raw = wd['w']
            nxt = words[i + 1] if i + 1 < len(words) else None
            brk = (
                len(cur) >= max_words
                or raw.rstrip()[-1:] in ',.!?:;'
                or nxt is None
                or (nxt and nxt['start'] - wd['end'] > max_gap)
            )
            if brk:
                phrases.append(dict(start=cur[0]['start'], end=cur[-1]['end'], words=cur))
                cur = []
    for i, p in enumerate(phrases):
        nxt = phrases[i + 1]['start'] if i + 1 < len(phrases) else p['end'] + 10.0
        p['show_until'] = min(nxt, p['end'] + linger)
    return phrases


def draw(fr, t, phrases, style=None):
    st = dict(BASE_STYLE, **(style or {}))
    ph = None
    for p in phrases:
        if p['start'] - 0.04 <= t < p['show_until']:
            ph = p
            break
    if ph is None:
        return
    is_vert = fr.PH > fr.PW
    size = float(st['size'])
    words = [(_clean(w['w']).upper() if st['upper'] else _clean(w['w']), w) for w in ph['words']]
    words = [(s, w) for s, w in words if s]
    if not words:
        return

    # Universal safe width: portrait fits inside x=8%..82% so TikTok/IG/YT right buttons never overlap
    max_w_frac = 0.74 if is_vert else 0.84
    center_x = fr.W * (0.45 if is_vert else 0.50)

    f = font('caption', size * fr.s)
    pad = (st['stroke_w'] * 1.8 + 0.08 * size) * fr.s
    space = f.getlength(' ') + pad
    widths = [f.getlength(s) for s, _ in words]
    total_px = sum(widths) + space * max(0, len(words) - 1)
    max_px = fr.PW * max_w_frac
    if total_px > max_px:
        k = max_px / total_px
        size *= k
        f = font('caption', size * fr.s)
        space = f.getlength(' ') + pad * k
        widths = [f.getlength(s) for s, _ in words]
        total_px = sum(widths) + space * max(0, len(words) - 1)

    y_des = fr.H * (st['y_vertical'] if is_vert else st['y'])
    x_des = center_x - (total_px / fr.s) / 2.0
    pin = ease_out_back(prog(t, ph['start'] - 0.04, ph['start'] + 0.14)) if st['anim'] else 1.0

    cur = None
    for _, w in words:
        if w['start'] - 0.02 <= t:
            cur = w

    for (s, w), wd_px in zip(words, widths):
        wd_des = wd_px / fr.s
        spoken = w is cur
        active = w['start'] - 0.02 <= t
        if not st['anim'] and not active:
            x_des += wd_des + space / fr.s
            continue
        col_name = st['hi'] if spoken else st['color']
        sc = 1.0 + (0.08 * (1.0 - prog(t, w['start'], w['start'] + 0.16)) if spoken and st['anim'] else 0.0)
        alpha = 1.0 if active else 0.86
        fr.text(
            x_des + wd_des / 2.0,
            y_des - (1.0 - pin) * 14.0,
            s,
            'caption',
            size * sc,
            col_name,
            anchor='mm',
            stroke=st['stroke_w'],
            stroke_color=st['stroke'],
            depth=0.9,
            alpha=alpha,
            track_kind='caption',
            track_label=s,
        )
        x_des += wd_des + space / fr.s
