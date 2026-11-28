"""2D Paper-Cut rendering engine: torn edges, cardstock rims, shadows, widgets, grain, and bbox tracking."""
import math
import os
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import ASSETS_DIR, load_channel

DEFAULT_PAL = {
    'parchment': '#F4ECD8',
    'midnight': '#161B2E',
    'navy': '#1F2A44',
    'amber': '#E9A825',
    'crimson': '#C83E3B',
    'sage': '#3D7A6E',
    'ochre': '#D97B29',
    'ink': '#1B1A22',
    'paper': '#FAF5E8',
    'cream': '#F4ECD8',
    'white': '#FFFFFF',
    'black': '#101218',
    'yellow': '#F7C948',
    'teal': '#3D7A6E',
    'slate': '#5A657D',
}


def get_palette():
    pal = dict(DEFAULT_PAL)
    pal.update(load_channel().get('palette') or {})
    return pal


PAL = get_palette()

FONTS = {
    'title': ['title.ttf', '/System/Library/Fonts/Supplemental/Futura.ttc'],
    'bold': ['bold.ttf', '/System/Library/Fonts/Supplemental/Futura.ttc'],
    'label': ['label.ttf', '/System/Library/Fonts/Avenir Next.ttc'],
    'caption': ['caption.ttf', '/System/Library/Fonts/Avenir Next.ttc'],
    'marker': ['marker.ttf', '/System/Library/Fonts/MarkerFelt.ttc'],
}


def clamp(v, a=0.0, b=1.0):
    return a if v < a else (b if v > b else v)


def lerp(a, b, t):
    return a + (b - a) * t


def prog(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t0 else 0.0
    return clamp((t - t0) / (t1 - t0))


def ease_out(u):
    u = clamp(u)
    return 1.0 - (1.0 - u) ** 3


def ease_in(u):
    u = clamp(u)
    return u ** 3


def ease_in_out(u):
    u = clamp(u)
    return 3 * u * u - 2 * u * u * u


def ease_out_back(u, s=1.70158):
    u = clamp(u) - 1.0
    return 1.0 + u * u * ((s + 1.0) * u + s)


def pop(t, t0, dur=0.32):
    if t < t0:
        return 0.0
    return ease_out_back(prog(t, t0, t0 + dur))


def wobble(t, amp=1.0, speed=2.2, seed=0):
    return amp * math.sin(t * speed + seed * 1.73)


def col(c, alpha=255):
    """Resolve palette name or hex '#RRGGBB' to (R, G, B, A)."""
    if isinstance(c, (tuple, list)):
        if len(c) == 3:
            return (int(c[0]), int(c[1]), int(c[2]), int(alpha))
        return (int(c[0]), int(c[1]), int(c[2]), int(c[3]))
    s = PAL.get(c, c)
    if isinstance(s, str) and s.startswith('#'):
        s = s.lstrip('#')
        if len(s) == 3:
            s = ''.join(ch * 2 for ch in s)
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        a = int(s[6:8], 16) if len(s) == 8 else int(alpha)
        return (r, g, b, a)
    return (244, 236, 216, int(alpha))


def shade(c, k=0.85):
    r, g, b, a = col(c)
    return (int(clamp(r * k, 0, 255)), int(clamp(g * k, 0, 255)), int(clamp(b * k, 0, 255)), a)


def mixc(a, b, t):
    ca, cb = col(a), col(b)
    return tuple(int(lerp(ca[i], cb[i], clamp(t))) for i in range(4))


FONT_WEIGHTS = {
    'bold': 700,
    'label': 750,
    'caption': 900,
}


@lru_cache(maxsize=256)
def font(name, size):
    sz = max(8, int(round(size)))
    font_dir = os.path.join(ASSETS_DIR, 'fonts')
    candidates = FONTS.get(name, [name])
    for cand in candidates:
        p = cand if os.path.isabs(cand) else os.path.join(font_dir, cand)
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, sz)
                if name in FONT_WEIGHTS:
                    try:
                        f.set_variation_by_axes([FONT_WEIGHTS[name]])
                    except Exception:
                        pass
                return f
            except Exception:
                pass
    for fb in ('/System/Library/Fonts/Helvetica.ttc', '/System/Library/Fonts/Supplemental/Arial.ttf'):
        if os.path.exists(fb):
            try:
                return ImageFont.truetype(fb, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def torn(pts, jitter=2.2, step=18.0, seed=1):
    """Subdivide polygon edges with subtle organic hand-cut paper wobble."""
    if jitter <= 0 or len(pts) < 3:
        return list(pts)
    rnd = random.Random(seed)
    out = []
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        segs = max(1, int(L / max(6.0, step)))
        nx, ny = (-dy / L, dx / L) if L > 1e-5 else (0.0, 0.0)
        for k in range(segs):
            u = k / segs
            px, py = x0 + dx * u, y0 + dy * u
            if k > 0:
                j = rnd.uniform(-jitter, jitter)
                px += nx * j
                py += ny * j
            out.append((px, py))
    return out


def rect_pts(x, y, w, h, rot=0.0):
    pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if rot:
        cx, cy = x + w / 2.0, y + h / 2.0
        pts = rot_pts(pts, rot, cx, cy)
    return pts


def rot_pts(pts, angle_deg, cx, cy):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def add_paper_rim(img, rim_px=3, rim_color=(250, 245, 232), shadow_px=0):
    """Add a crisp hand-cut matte white cardstock rim around an RGBA cutout PNG."""
    im = img.convert('RGBA')
    if rim_px <= 0 and shadow_px <= 0:
        return im
    pad = int(rim_px + shadow_px + 4)
    w, h = im.size
    canvas = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    canvas.paste(im, (pad, pad), im)
    alpha = canvas.getchannel('A')

    out = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    if shadow_px > 0:
        sh = alpha.filter(ImageFilter.GaussianBlur(shadow_px))
        sh_layer = Image.new('RGBA', canvas.size, (12, 14, 22, 0))
        sh_alpha = np.clip(np.array(sh, np.float32) * 0.42, 0, 255).astype(np.uint8)
        sh_layer.putalpha(Image.fromarray(sh_alpha))
        out.alpha_composite(sh_layer, (int(shadow_px * 0.5), int(shadow_px * 0.7)))

    if rim_px > 0:
        # Dilate alpha for crisp cardstock border
        size_k = max(3, int(rim_px * 2) | 1)
        dil = alpha.filter(ImageFilter.MaxFilter(size_k))
        dil = dil.filter(ImageFilter.GaussianBlur(0.6))
        rim_layer = Image.new('RGBA', canvas.size, rim_color + (255,))
        rim_layer.putalpha(dil)
        out.alpha_composite(rim_layer)

    out.alpha_composite(canvas)
    return out


@lru_cache(maxsize=16)
def _grain_tile(w, h, strength=7):
    rng = np.random.default_rng(42)
    g = rng.integers(-strength, strength + 1, size=(h, w, 1), dtype=np.int16)
    return g


@lru_cache(maxsize=16)
def _vignette_mask(w, h, strength=0.22):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / max(1, w - 1) - 0.5) * 2.0
    ny = (yy / max(1, h - 1) - 0.5) * 2.0
    r2 = np.clip(nx * nx + ny * ny, 0.0, 2.0)
    mask = 1.0 - strength * np.clip((r2 - 0.45) / 1.15, 0.0, 1.0)
    return mask[:, :, None]


class Frame:
    """Design-unit 2D paper canvas composited at pixel resolution (PW x PH)."""

    def __init__(self, pw, ph, bg='parchment', unit=1.5):
        self.PW = int(pw)
        self.PH = int(ph)
        self.s = float(unit)
        self.W = self.PW / self.s
        self.H = self.PH / self.s
        if bg is None:
            self.img = Image.new('RGBA', (self.PW, self.PH), (0, 0, 0, 0))
        else:
            self.img = Image.new('RGBA', (self.PW, self.PH), col(bg, 255))
        # Track painted element bounding boxes in pixel coords: (kind, label, (x0, y0, x1, y1))
        self.boxes = []

    def _px(self, x, y):
        return (x * self.s, y * self.s)

    def paste_bg(self, bg_img):
        """Paste a full-frame RGB/RGBA background image (e.g., Blender render)."""
        if bg_img.size != (self.PW, self.PH):
            bg_img = bg_img.resize((self.PW, self.PH), Image.LANCZOS)
        if bg_img.mode != 'RGBA':
            bg_img = bg_img.convert('RGBA')
        self.img.alpha_composite(bg_img)

    def poly(self, pts, fill, depth=4.0, jitter=1.8, seed=1, alpha=1.0, rim=0.0, rim_color='paper'):
        ppts = [self._px(x, y) for x, y in pts]
        if jitter > 0:
            ppts = torn(ppts, jitter=jitter * self.s, step=16.0 * self.s, seed=seed)
        c = col(fill, int(255 * clamp(alpha)))
        xs = [p[0] for p in ppts]
        ys = [p[1] for p in ppts]
        pad = int((depth * 2.5 + rim + 8) * self.s)
        x0 = max(0, int(min(xs)) - pad)
        y0 = max(0, int(min(ys)) - pad)
        x1 = min(self.PW, int(max(xs)) + pad)
        y1 = min(self.PH, int(max(ys)) + pad)
        if x1 <= x0 or y1 <= y0:
            return (0, 0, 0, 0)
        lw, lh = x1 - x0, y1 - y0
        lpts = [(px - x0, py - y0) for px, py in ppts]
        if depth > 0:
            sh = Image.new('RGBA', (lw, lh), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh)
            off_x, off_y = depth * 0.65 * self.s, depth * 0.9 * self.s
            sd.polygon([(px + off_x, py + off_y) for px, py in lpts], fill=(10, 12, 20, int(95 * clamp(alpha))))
            sh = sh.filter(ImageFilter.GaussianBlur(max(1.0, depth * 0.85 * self.s)))
            self.img.alpha_composite(sh, (x0, y0))
        layer = Image.new('RGBA', (lw, lh), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        if rim > 0:
            d.polygon(lpts, fill=col(rim_color, int(255 * clamp(alpha))))
            # Draw slightly inset or just stroke outline
            d.line(lpts + [lpts[0]], fill=col(rim_color, int(255 * clamp(alpha))), width=max(1, int(rim * 2 * self.s)))
        d.polygon(lpts, fill=c)
        self.img.alpha_composite(layer, (x0, y0))
        return (int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)))

    def rect(self, x, y, w, h, fill, rot=0.0, depth=4.0, jitter=1.6, seed=1, alpha=1.0, rim=0.0):
        return self.poly(rect_pts(x, y, w, h, rot), fill, depth=depth, jitter=jitter, seed=seed, alpha=alpha, rim=rim)

    def circle(self, cx, cy, r, fill, depth=4.0, jitter=1.2, seed=1, alpha=1.0, n=28):
        pts = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        return self.poly(pts, fill, depth=depth, jitter=jitter, seed=seed, alpha=alpha)

    def paste_cutout(self, img, x, y, h=None, w=None, anchor='bottom', flip=False, rot=0.0,
                     alpha=1.0, rim=3, shadow=5, track_kind='prop', track_label=''):
        """Paste an RGBA cutout PNG scaled in design units with optional white cardstock rim + shadow."""
        im = img.convert('RGBA')
        if flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        if rim or shadow:
            im = add_paper_rim(im, rim_px=rim, shadow_px=shadow)
        ow, oh = im.size
        if h is not None:
            th = max(2, int(round(h * self.s)))
            tw = max(2, int(round(th * ow / max(1, oh))))
        elif w is not None:
            tw = max(2, int(round(w * self.s)))
            th = max(2, int(round(tw * oh / max(1, ow))))
        else:
            tw, th = ow, oh
        im = im.resize((tw, th), Image.LANCZOS)
        if rot:
            im = im.rotate(-rot, resample=Image.BICUBIC, expand=True)
            tw, th = im.size
        if alpha < 1.0:
            a = im.getchannel('A')
            im.putalpha(Image.fromarray(np.clip(np.array(a, np.float32) * clamp(alpha), 0, 255).astype(np.uint8)))
        px, py = self._px(x, y)
        if anchor == 'bottom':
            ox, oy = int(round(px - tw / 2)), int(round(py - th))
        elif anchor == 'top':
            ox, oy = int(round(px - tw / 2)), int(round(py))
        else:
            ox, oy = int(round(px - tw / 2)), int(round(py - th / 2))
        self.img.alpha_composite(im, (ox, oy))
        bbox = (ox, oy, ox + tw, oy + th)
        if track_kind:
            self.boxes.append((track_kind, track_label, bbox))
        return bbox

    def text(self, x, y, s, font_name='title', size=48, color='ink', anchor='mm',
             stroke=0, stroke_color='ink', depth=1.0, alpha=1.0, track_kind='', track_label=''):
        if not s:
            return (0, 0, 0, 0)
        f = font(font_name, size * self.s)
        px, py = self._px(x, y)
        sw = max(0, int(round(stroke * self.s)))
        layer = Image.new('RGBA', (self.PW, self.PH), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bbox = d.textbbox((px, py), s, font=f, anchor=anchor, stroke_width=sw)
        if depth > 0:
            off = max(1, int(round(depth * 2.2 * self.s)))
            d.text((px + off, py + off), s, font=f, fill=(10, 12, 20, int(115 * clamp(alpha))),
                   anchor=anchor, stroke_width=sw, stroke_fill=(10, 12, 20, int(115 * clamp(alpha))))
        d.text((px, py), s, font=f, fill=col(color, int(255 * clamp(alpha))), anchor=anchor,
               stroke_width=sw, stroke_fill=col(stroke_color, int(255 * clamp(alpha))) if sw else None)
        self.img.alpha_composite(layer)
        if track_kind:
            self.boxes.append((track_kind, track_label or s, bbox))
        return bbox

    def banner(self, cx, cy, s, color='amber', text_color='ink', scale=1.0, rot=-1.2, alpha=1.0):
        if scale <= 0.01 or not s:
            return (0, 0, 0, 0)
        txt = str(s).upper()
        max_w = self.W * 0.72
        sz = 46 * scale
        f = font('title', sz * self.s)
        tw = f.getlength(txt) / self.s
        if tw > max_w:
            sz *= max_w / tw
            f = font('title', sz * self.s)
            tw = f.getlength(txt) / self.s
        pad_x, pad_y = 26 * scale, 16 * scale
        bw, bh = tw + pad_x * 2, sz * 1.18 + pad_y * 2
        box = self.rect(cx - bw / 2, cy - bh / 2, bw, bh, color, rot=rot, depth=5.0, jitter=1.8,
                        seed=hash(txt) & 0xFFFF, alpha=alpha, rim=2.0)
        self.text(cx, cy, txt, 'title', sz, text_color, anchor='mm', depth=0.6, alpha=alpha)
        self.boxes.append(('text', f'banner:{txt}', box))
        return box

    def stamp(self, cx, cy, s, color='crimson', scale=1.0, rot=-6.0, alpha=1.0):
        if scale <= 0.01 or not s:
            return (0, 0, 0, 0)
        txt = str(s).upper()
        max_w = self.W * 0.68
        sz = 52 * scale
        f = font('marker', sz * self.s)
        tw = f.getlength(txt) / self.s
        if tw > max_w:
            sz *= max_w / tw
            f = font('marker', sz * self.s)
            tw = f.getlength(txt) / self.s
        bw, bh = tw + 36 * scale, sz * 1.25 + 22 * scale
        box = self.rect(cx - bw / 2, cy - bh / 2, bw, bh, 'paper', rot=rot, depth=5.5, jitter=2.2,
                        seed=(hash(txt) + 7) & 0xFFFF, alpha=alpha)
        self.text(cx, cy, txt, 'marker', sz, color, anchor='mm', stroke=2.0, stroke_color='ink', depth=0.8, alpha=alpha)
        self.boxes.append(('text', f'stamp:{txt}', box))
        return box

    def tag(self, cx, cy, s, bg='paper', text_color='ink', scale=1.0, alpha=1.0):
        if scale <= 0.01 or not s:
            return (0, 0, 0, 0)
        txt = str(s).upper()
        max_w = self.W * 0.68
        sz = 28 * scale
        f = font('label', sz * self.s)
        tw = f.getlength(txt) / self.s
        if tw > max_w:
            sz *= max_w / tw
            f = font('label', sz * self.s)
            tw = f.getlength(txt) / self.s
        bw, bh = tw + 28 * scale, sz * 1.25 + 16 * scale
        box = self.rect(cx - bw / 2, cy - bh / 2, bw, bh, bg, rot=0.6, depth=3.5, jitter=1.4,
                        seed=(hash(txt) + 19) & 0xFFFF, alpha=alpha, rim=1.5)
        self.text(cx, cy, txt, 'label', sz, text_color, anchor='mm', depth=0.3, alpha=alpha)
        self.boxes.append(('text', f'tag:{txt}', box))
        return box

    def badge(self, cx, cy, s, color='sage', scale=1.0, alpha=1.0):
        return self.tag(cx, cy, s, bg=color, text_color='paper', scale=scale, alpha=alpha)

    def sfx_word(self, cx, cy, s, color='amber', scale=1.0, alpha=1.0):
        if scale <= 0.01 or not s:
            return (0, 0, 0, 0)
        return self.text(cx, cy, str(s).upper(), 'marker', 44 * scale, color, anchor='mm',
                         stroke=4.0, stroke_color='ink', depth=1.2, alpha=alpha,
                         track_kind='text', track_label=f'sfx:{s}')

    def finish(self, grain=6, vignette=0.20):
        """Apply subtle paper-fiber grain and cinema vignette, returning RGB PIL Image."""
        arr = np.array(self.img.convert('RGB'), dtype=np.float32)
        if vignette > 0:
            arr *= _vignette_mask(self.PW, self.PH, vignette)
        if grain > 0:
            arr += _grain_tile(self.PW, self.PH, grain)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGB')
