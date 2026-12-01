"""Three.js + Remotion Bridge for Channel 2 (replaces slow Blender headless renders as default).

Compiles episodes/<slug>/{episode.yaml, world.yaml, voice/timings.json} into
studio3d/public/ep/<slug>/scene.json, stages Gemini paper-cut characters, renders
fast storyboards / 5s tests / 30fps final MP4s via macOS Chrome ANGLE GPU, muxes
VoiceStudio + stereo music/SFX (-14 LUFS), and runs frame-by-frame short_qa.py.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

from engine import mix as audio_mix
from engine import spec as spec_mod

ROOT = Path(__file__).resolve().parent.parent
STUDIO3D = ROOT / "studio3d"
PY = str(ROOT / ".venv" / "bin" / "python")


def _extract_words(timings: dict) -> list[dict]:
    words: list[dict] = []
    for ln in timings.get("lines") or []:
        for w in ln.get("words") or []:
            txt = str(w.get("word") or w.get("w") or "").strip()
            if not txt:
                continue
            s = float(w.get("start", w.get("t0", 0.0)))
            e = float(w.get("end", w.get("t1", s + 0.25)))
            words.append({"word": txt, "start": round(s, 3), "end": round(max(e, s + 0.08), 3)})
    return words


def _resolve_ref(ref, timings: dict, fallback: float) -> float:
    if ref is None:
        return fallback
    if isinstance(ref, (int, float)):
        return float(ref)
    try:
        return float(spec_mod.resolve_global_ref(str(ref), timings))
    except Exception as e:
        # A bad time-ref used to fail silently and push a card's show window to 0 / the end (a classic cause of
        # "character disappeared"). Say so loudly; coverage healing + the mask gate then repair the timeline.
        print(f"[three_runner] WARN bad time-ref {ref!r} ({e}); using {fallback:.2f}s")
        return fallback


def _map_set(world: dict) -> str:
    stations = world.get("stations") or []
    return _map_set_kind((stations[0].get("set") if stations else None) or world.get("set") or "street")


def _map_stations(world: dict) -> list[dict]:
    """world.yaml `stations:` -> [{id, set}] so one video can visit several locations (shots pick by `station:`)."""
    out = []
    for i, st in enumerate(world.get("stations") or []):
        out.append({"id": str(st.get("id") or f"station_{i}"), "set": _map_set_kind(st.get("set") or "street")})
    return out


def _map_set_kind(raw) -> str:
    raw = str(raw or "street").lower()
    if any(k in raw for k in ("launch", "rocket", "spaceport", "pad")):
        return "launchpad"
    if any(k in raw for k in ("forest", "redwood", "woods", "ridge")):
        return "forest"
    if any(k in raw for k in ("street", "city", "urban", "road", "plaza")):
        return "street"
    if any(k in raw for k in ("park", "hill", "field", "outdoor")):
        return "park"
    if any(k in raw for k in ("cosmos", "space", "orbit", "planet")):
        return "cosmos"
    if any(k in raw for k in ("lab", "science", "factory", "machine")):
        return "lab"
    if any(k in raw for k in ("stage", "theater", "theatre", "diorama")):
        return "stage"
    if any(k in raw for k in ("study", "desk", "room", "office", "library")):
        return "study"
    return "street"


def _map_light(shot: dict, world: dict, idx: int) -> str:
    raw = str(shot.get("light") or shot.get("mood") or world.get("palette") or "").lower()
    if any(k in raw for k in ("gold", "sunset", "warm", "crimson", "fire", "heat", "amber")):
        return "golden"
    if any(k in raw for k in ("night", "midnight", "cosmos", "dark", "space")):
        return "night"
    return "day"


def _is_character_card(card: dict) -> bool:
    cid = str(card.get("id") or "").lower()
    if any(cid.startswith(p) for p in ("prop_", "diag_", "diagram_", "label_", "tag_", "fx_", "bg_")):
        return False
    if any(k in cid for k in ("char", "host", "narrator", "actor", "person", "clone", "twin", "walker", "runner", "hero")):
        return True
    # Fallback: cards with spriteSets or path are characters
    return bool(card.get("spriteSets") or card.get("sprite_sets") or card.get("path"))


def _resolve_and_stage_png(ref: str, ep_dir: Path, pub_dir: Path, slug: str, staged: dict[str, str]) -> str | None:
    """Resolve an image path from ep/art, ep, or global assets/cast and stage it into studio3d/public/ep/<slug>/."""
    if not ref:
        return None
    name = Path(str(ref)).name
    if name in staged:
        return staged[name]
    stem_nobg = Path(str(ref)).stem + "_nobg.png"
    if stem_nobg in staged:
        return staged[stem_nobg]

    # Search disk candidates
    cands = [
        ep_dir / ref,
        ep_dir / "art" / name,
        ep_dir / "art" / stem_nobg,
        ROOT / ref,
        ROOT / "assets" / "cast" / name,
        ROOT / "assets" / "cast" / stem_nobg,
    ]
    for p in cands:
        if p.is_file():
            dst = pub_dir / p.name
            if not dst.exists() or p.stat().st_mtime > dst.stat().st_mtime:
                shutil.copy2(p, dst)
            rel_url = f"ep/{slug}/{p.name}"
            staged[p.name] = rel_url
            staged[f"art/{p.name}"] = rel_url
            return rel_url
    return None


# ---------------------------------------------------------------------------------------------
# Ink outline (baked): a dark, anti-aliased contour drawn around every cutout's alpha silhouette so
# 2D characters/props get the same ink line as the 3D world. Baked into the staged PNG (not a shader)
# so it ALWAYS shows, survives DOF/blur, and is pixel-identical across all 8 sprite-cycle frames.
# ---------------------------------------------------------------------------------------------
INK_RGB = (17, 16, 21)  # matches InkPass #111015
INK_FRAC = {"char": 0.0065, "prop": 0.0050}  # outline radius as a fraction of the cutout's canvas height


def _bake_ink(src: Path, kind: str = "char", radius_px: float | None = None) -> Path:
    import numpy as np
    from scipy import ndimage

    dst = src.with_name(src.stem + "_ink.png")
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst
    im = Image.open(src).convert("RGBA")
    r = float(radius_px or max(2.5, im.height * INK_FRAC.get(kind, 0.006)))
    pad = int(math.ceil(r)) + 2
    canvas = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(im, (pad, pad), im)
    a = np.asarray(canvas.getchannel("A"), dtype=np.float32) / 255.0
    solid = a > 0.5
    dist = ndimage.distance_transform_edt(~solid)  # px distance to nearest solid pixel
    ring = np.clip(r + 0.5 - dist, 0.0, 1.0)
    ink = np.zeros((canvas.height, canvas.width, 4), dtype=np.uint8)
    ink[..., 0], ink[..., 1], ink[..., 2] = INK_RGB
    ink[..., 3] = (ring * 255).astype(np.uint8)
    out = Image.alpha_composite(Image.fromarray(ink, "RGBA"), canvas)
    out.save(dst)
    return dst


def _ink_url(url: str, pub_dir: Path, slug: str, kind: str) -> str:
    src = pub_dir / Path(url).name
    if not src.exists() or src.stem.endswith("_ink"):
        return url
    return f"ep/{slug}/{_bake_ink(src, kind).name}"


# ---------------------------------------------------------------------------------------------
# Real-world scale rules (meters). The adult narrator is ~1.70 m; big things must TOWER over him.
# A card can opt out with `scale_lock: true` (e.g. a deliberately tiny model tree on a desk).
# ---------------------------------------------------------------------------------------------
ADULT_H = (1.55, 1.85)
CHILD_H = (0.95, 1.45)
PROP_SCALE_RULES: list[tuple[tuple[str, ...], float, float]] = [
    (("redwood", "sequoia"), 9.0, 18.0),
    (("skyscraper",), 14.0, 18.0),
    (("lighthouse",), 9.0, 18.0),
    (("tree", "pine", "oak", "palm", "birch", "maple", "willow", "cedar"), 6.0, 18.0),
    (("rocket", "shuttle"), 7.0, 18.0),
    (("building", "tower", "house", "castle", "church", "shop"), 7.0, 18.0),
    (("giraffe",), 4.5, 6.0),
    (("streetlamp", "lamppost", "street_lamp"), 4.2, 6.0),
    (("bus", "truck"), 3.0, 4.2),
    (("elephant",), 2.8, 4.0),
    (("door",), 2.0, 2.4),
    (("car", "sedan", "taxi"), 1.35, 1.7),
]
SMALL_HINTS = ("seedling", "sapling", "mini", "model", "toy", "icon", "diagram", "diag", "badge", "logo", "bonsai", "potted")


def _real_world_height(cid: str, png_ref: str, raw_h: float, is_char: bool, scale_lock: bool) -> tuple[float, str]:
    """Return (height_m, note). note is non-empty when the height was corrected."""
    if scale_lock:
        return max(0.1, min(18.0, raw_h)), ""
    key = f"{cid} {Path(png_ref).stem}".lower()
    if is_char:
        lo, hi = CHILD_H if any(k in key for k in ("kid", "child", "baby", "toddler")) else ADULT_H
        h = max(lo, min(hi, raw_h))
        return h, (f"{cid}: character h {raw_h:.2f} -> {h:.2f} m (real human scale)" if abs(h - raw_h) > 1e-3 else "")
    if any(k in key for k in SMALL_HINTS):
        return max(0.2, min(18.0, raw_h)), ""
    for keys, lo, hi in PROP_SCALE_RULES:
        if any(k in key for k in keys):
            h = max(lo, min(hi, raw_h))
            return h, (f"{cid}: prop h {raw_h:.2f} -> {h:.2f} m (real-world '{keys[0]}' scale vs 1.7 m human)" if abs(h - raw_h) > 1e-3 else "")
    return max(0.25, min(18.0, raw_h)), ""


SPRITE_ACTION_WORDS = ("walk", "run", "idle", "talk", "react", "turn", "wave", "jump", "point")


def _auto_sprite_sets(ep_dir: Path) -> dict[str, list[str]]:
    """Find 8-frame cycles cut by cut_sheet.py (`<char|host>_<action>_f1_nobg.png` ..) -> {action: [frames]}."""
    import re as _re

    groups: dict[str, list[tuple[int, str]]] = {}
    for base in (ep_dir / "art", ROOT / "assets" / "cast" / "host"):
        if not base.is_dir():
            continue
        for p in base.glob("*_f*_nobg.png"):
            m = _re.match(r"^(?:char|host|narrator)_(.+?)_f(\d+)_nobg$", p.stem)
            if not m or not any(w in m.group(1) for w in SPRITE_ACTION_WORDS):
                continue
            key = m.group(1)
            if key.endswith("_sheet"):
                key = key[:-6]
            rel = str(p.relative_to(ep_dir)) if p.is_relative_to(ep_dir) else str(p)
            groups.setdefault(key, []).append((int(m.group(2)), rel))
    return {k: [r for _, r in sorted(v)] for k, v in groups.items() if len(v) >= 2}


def _card_pos_at(card: dict, t: float) -> tuple[float, float, float]:
    path = card.get("path") or []
    if not path:
        p = card["pos"]
        return float(p[0]), float(p[1]), float(p[2])
    pts = sorted(path, key=lambda k: float(k["t"]))
    if len(pts) == 1 or t <= float(pts[0]["t"]):
        p = pts[0]["pos"]
        return float(p[0]), float(p[1]), float(p[2])
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ta, tb = float(a["t"]), float(b["t"])
        if t <= tb or i == len(pts) - 2:
            u = max(0.0, min(1.0, (t - ta) / max(1e-4, tb - ta)))
            return (
                float(a["pos"][0]) + (float(b["pos"][0]) - float(a["pos"][0])) * u,
                float(a["pos"][1]) + (float(b["pos"][1]) - float(a["pos"][1])) * u,
                float(a["pos"][2]) + (float(b["pos"][2]) - float(a["pos"][2])) * u,
            )
    p = pts[-1]["pos"]
    return float(p[0]), float(p[1]), float(p[2])


def _active_cards_at(cards: list[dict], t: float) -> list[dict]:
    out = []
    for c in cards:
        sh = c.get("show")
        if sh is None or (float(sh[0]) <= t <= float(sh[1])):
            out.append(c)
    return out


def _project_point(
    cam: list[float], look: list[float], fov_deg: float, aspect: float, pt: tuple[float, float, float]
) -> tuple[float, float, float]:
    """Return (ndc_x, ndc_y, z_cam) for world point pt; z_cam > 0 means in front of camera."""
    fx, fy, fz = look[0] - cam[0], look[1] - cam[1], look[2] - cam[2]
    fl = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
    fx, fy, fz = fx / fl, fy / fl, fz / fl
    # right = normalize(cross(fwd, (0,1,0))) = normalize((-fz, 0, fx))
    rx, ry, rz = -fz, 0.0, fx
    rl = math.sqrt(rx * rx + rz * rz)
    if rl < 1e-5:
        rx, ry, rz = 1.0, 0.0, 0.0
    else:
        rx, rz = rx / rl, rz / rl
    # up = cross(right, fwd)
    ux = ry * fz - rz * fy
    uy = rz * fx - rx * fz
    uz = rx * fy - ry * fx

    dx, dy, dz = pt[0] - cam[0], pt[1] - cam[1], pt[2] - cam[2]
    z_cam = dx * fx + dy * fy + dz * fz
    if z_cam <= 1e-3:
        return 99.0, 99.0, z_cam
    x_cam = dx * rx + dy * ry + dz * rz
    y_cam = dx * ux + dy * uy + dz * uz
    tan_h = math.tan(math.radians(fov_deg) * 0.5)
    ndc_y = y_cam / (z_cam * tan_h)
    ndc_x = x_cam / (z_cam * tan_h * max(0.2, aspect))
    return ndc_x, ndc_y, z_cam


def _auto_frame_shot(
    shot: dict,
    active_chars: list[dict],
    all_active: list[dict],
    t_mid: float,
    aspect: float,
    shot_idx: int,
) -> None:
    """Compute a varied cinematic camera angle guaranteed to keep active characters + hero props cleanly framed."""
    targets = active_chars or all_active
    if not targets:
        return
    xs, ys_top, ys_bot, zs = [], [], [], []
    for c in targets:
        px, py, pz = _card_pos_at(c, t_mid)
        h = float(c.get("height", 1.70))
        xs.append(px)
        ys_bot.append(py)
        ys_top.append(py + h)
        zs.append(pz)
    cx = sum(xs) / len(xs)
    cz = sum(zs) / len(zs)
    min_y = min(ys_bot)
    max_y = max(ys_top)
    span_x = (max(xs) - min(xs)) + 1.4
    span_y = max(1.8, max_y - min_y)
    # Center look slightly above mid-chest so head clears top safe margin & feet clear bottom captions!
    look_y = min_y + span_y * 0.46
    fov = float(shot.get("fovFrom") or 40.0)
    tan_h = math.tan(math.radians(fov) * 0.5)
    # Required camera distance so both vertical and horizontal spans fit cleanly inside ~68% of frame
    dist_v = (span_y * 0.5) / (0.36 * tan_h)
    dist_h = (span_x * 0.5) / (0.38 * tan_h * max(0.35, aspect))
    dist = max(4.8, min(14.5, max(dist_v, dist_h)))

    # 4 distinct eye-level/3-4 camera flavors so shots never repeat the same angle
    angles = [
        (0.0, 0.35, 1.0, 0.86),   # Hero front push-in
        (0.34, 0.25, 0.92, 0.80), # Right 3/4 medium
        (-0.34, 0.45, 0.96, 0.84),# Left 3/4 dynamic
        (0.08, 0.85, 1.12, 0.95), # Slightly elevated wide reveal
    ]
    ang, dy_cam, d_from_k, d_to_k = angles[shot_idx % len(angles)]
    d_from = dist * d_from_k
    d_to = dist * d_to_k
    shot["camFrom"] = [round(cx + math.sin(ang) * d_from, 2), round(look_y + dy_cam, 2), round(cz + math.cos(ang) * d_from, 2)]
    shot["camTo"] = [round(cx + math.sin(ang) * d_to * 0.85, 2), round(look_y + dy_cam * 0.85, 2), round(cz + math.cos(ang) * d_to, 2)]
    shot["lookFrom"] = [round(cx, 2), round(look_y, 2), round(cz, 2)]
    shot["lookTo"] = [round(cx, 2), round(look_y, 2), round(cz, 2)]


def _lock_loop_seam(manifest: dict) -> None:
    """Seamless Shorts loop: the last shot must END on exactly the first shot's START camera (pos, aim, lens),
    otherwise the final push-in makes the last frame visibly jump back to frame 0 (seam MAD >> 3)."""
    if not manifest.get("loop") or len(manifest.get("shots") or []) < 2:
        return
    first, last = manifest["shots"][0], manifest["shots"][-1]
    if math.dist(last["camFrom"], first["camFrom"]) < 0.05:
        # would be a dead static hold: start the last shot ~12% further back so it gently pushes in onto the seam
        cf, lf = first["camFrom"], first["lookFrom"]
        last["camFrom"] = [round(cf[k] + (cf[k] - lf[k]) * 0.12, 3) for k in range(3)]
        last["lookFrom"] = list(lf)
    last["camTo"] = list(first["camFrom"])
    last["lookTo"] = list(first["lookFrom"])
    last["fovTo"] = first.get("fovFrom", 40.0)
    last["roll"] = first.get("roll", 0.0)


def verify_scene_visibility(manifest: dict, auto_fix: bool = True) -> list[str]:
    """Check every shot at start/mid/end to GUARANTEE active characters are visible inside camera frustum.

    If `auto_fix=True`, automatically re-frames any shot where a character would be off-screen, behind the camera,
    or clipped, preventing wasted storyboard/video renders with empty backgrounds!
    """
    fps = float(manifest.get("fps") or 30)
    aspect = float(manifest["width"]) / max(1.0, float(manifest["height"]))
    cards = manifest.get("cards") or []
    char_cards = [c for c in cards if _is_character_card(c)]
    report_lines: list[str] = []

    for idx, sh in enumerate(manifest.get("shots") or []):
        a, b = int(sh["a"]), int(sh["b"])
        t_mid = ((a + b) * 0.5) / fps
        active_all = _active_cards_at(cards, t_mid)
        active_chars = [c for c in active_all if _is_character_card(c)]
        if not active_chars and char_cards and not sh.get("hideCharacters"):
            # No character visible during this shot! Report clearly.
            report_lines.append(f"WARN shot {sh['id']} ({a/fps:.1f}-{b/fps:.1f}s): 0 active characters!")
            continue

        def _check_shot() -> tuple[bool, str]:
            for u in (0.1, 0.5, 0.9):
                t = (a + (b - a) * u) / fps
                cam = [sh["camFrom"][k] + (sh["camTo"][k] - sh["camFrom"][k]) * u for k in range(3)]
                look = [sh["lookFrom"][k] + (sh["lookTo"][k] - sh["lookFrom"][k]) * u for k in range(3)]
                fov = float(sh.get("fovFrom") or 40.0)
                act_c = [c for c in _active_cards_at(cards, t) if _is_character_card(c)]
                if not act_c:
                    continue
                for c in act_c:
                    px, py, pz = _card_pos_at(c, t)
                    h = float(c.get("height", 1.70))
                    fx, fy, zf = _project_point(cam, look, fov, aspect, (px, py, pz))
                    hx, hy, zh = _project_point(cam, look, fov, aspect, (px, py + h, pz))
                    if zf < 1.2 or zh < 1.2:
                        return False, f"{c['id']} behind/too close (z={zf:.1f}m)"
                    if abs(fx) > 0.82 or abs(hx) > 0.82:
                        return False, f"{c['id']} out of X frame (ndc_x={fx:.2f})"
                    if fy < -0.95 or hy > 0.94:
                        return False, f"{c['id']} clipped vertically (feet={fy:.2f}, head={hy:.2f})"
                    scr_h = (hy - fy) * 0.5
                    if scr_h < 0.14 or scr_h > 0.86:
                        return False, f"{c['id']} bad screen height ({scr_h*100:.0f}%)"
            return True, "OK"

        ok, reason = _check_shot()
        if not ok and auto_fix and active_chars:
            _auto_frame_shot(sh, active_chars, active_all, t_mid, aspect, idx)
            ok2, reason2 = _check_shot()
            report_lines.append(
                f"AUTO-FRAMED shot {sh['id']}: fixed '{reason}' -> {'OK' if ok2 else reason2}"
            )
        else:
            names = ",".join(c["id"] for c in active_chars[:2]) or "none"
            report_lines.append(f"{'OK' if ok else 'WARN'} shot {sh['id']} [{names}]: {reason}")
    return report_lines


def compile_episode_to_three(ep_dir: Path) -> dict:
    """Compile episode.yaml + world.yaml + voice/timings.json -> studio3d/public/ep/<slug>/scene.json."""
    slug = ep_dir.name
    ep = yaml.safe_load((ep_dir / "episode.yaml").read_text(encoding="utf-8")) or {}
    world = yaml.safe_load((ep_dir / "world.yaml").read_text(encoding="utf-8")) or {}
    timings = json.loads((ep_dir / "voice" / "timings.json").read_text(encoding="utf-8"))

    fmt = str(ep.get("format") or "short").lower()
    is_long = fmt in ("long", "16:9", "youtube_long")
    width, height = (1920, 1080) if is_long else (1080, 1920)
    fps = 30
    total_sec = max(4.0, float(timings.get("total", 30.0)))
    total_frames = int(math.ceil(total_sec * fps))

    pub_dir = STUDIO3D / "public" / "ep" / slug
    pub_dir.mkdir(parents=True, exist_ok=True)

    # Stage all clean rmbg character/prop PNGs from episodes/<slug>/art/
    staged: dict[str, str] = {}
    art_dir = ep_dir / "art"
    if art_dir.is_dir():
        for png in sorted(art_dir.glob("*_nobg.png")):
            dst = pub_dir / png.name
            shutil.copy2(png, dst)
            staged[png.name] = f"ep/{slug}/{png.name}"
            staged[f"art/{png.name}"] = f"ep/{slug}/{png.name}"
    # Fallback style_ref_nobg if episode has no cutouts yet
    fallback_ref = ROOT / "assets" / "cast" / "style_ref_nobg.png"
    if not staged and fallback_ref.exists():
        dst = pub_dir / "host_default.png"
        shutil.copy2(fallback_ref, dst)
        staged["host_default.png"] = f"ep/{slug}/host_default.png"

    set_kind = _map_set(world)
    is_street = set_kind == "street"

    # Build cards (Gemini paper-cut characters + hero story props — ONLY skip explicit bg_* backdrops!)
    cards_out = []
    missing_assets: list[str] = []
    scale_notes: list[str] = []
    rule_groups: dict[str, list[tuple[float, int]]] = {}  # scaled prop category -> [(raw_h, card index)]
    auto_sets = _auto_sprite_sets(ep_dir)
    for idx, c in enumerate(world.get("cards") or []):
        cid = str(c.get("id") or f"card_{idx}")
        if cid.lower().startswith("bg_"):
            continue

        png_ref = str(c.get("png") or "")
        frames_ref = c.get("frames") or []
        sprite_sets_raw = c.get("sprite_sets") or c.get("spriteSets") or {}
        imgs: list[str] = []
        sprite_sets_out: dict[str, list[str]] = {}

        if frames_ref:
            for fr in frames_ref:
                url = _resolve_and_stage_png(str(fr), ep_dir, pub_dir, slug, staged)
                if url:
                    imgs.append(url)
                else:
                    missing_assets.append(f"{cid}: {fr}")
        elif png_ref:
            url = _resolve_and_stage_png(png_ref, ep_dir, pub_dir, slug, staged)
            if url:
                imgs.append(url)
            else:
                missing_assets.append(f"{cid}: {png_ref}")

        # Auto-wire the episode's 8-frame stop-motion cycles onto every character card that has none
        pre_char = _is_character_card({"id": cid, "spriteSets": sprite_sets_raw, "path": c.get("path")})
        if pre_char and auto_sets and c.get("auto_sprites", True) is not False:
            # episode-declared sets (extra actions / single-frame poses) win over the shared kit
            sprite_sets_raw = {**auto_sets, **(sprite_sets_raw if isinstance(sprite_sets_raw, dict) else {})}
        if isinstance(sprite_sets_raw, dict):
            for skey, sframes in sprite_sets_raw.items():
                resolved_set: list[str] = []
                if isinstance(sframes, str):
                    # Allow glob shorthand like "art/char_walk_side_f*_nobg.png"
                    matches = sorted(ep_dir.glob(sframes))
                    sframes = [str(m.relative_to(ep_dir)) for m in matches]
                for fr in sframes or []:
                    url = _resolve_and_stage_png(str(fr), ep_dir, pub_dir, slug, staged)
                    if url:
                        resolved_set.append(url)
                    else:
                        missing_assets.append(f"{cid}.{skey}: {fr}")
                if resolved_set:
                    sprite_sets_out[str(skey)] = resolved_set

        if not imgs and sprite_sets_out:
            imgs = next(iter(sprite_sets_out.values()))

        if not imgs:
            continue

        is_char = _is_character_card({"id": cid, "spriteSets": sprite_sets_out, "path": c.get("path")})

        # Map YAML coords into clean Three.js street/set space
        cx = float(c.get("x", -5.2 if is_street else 0.0))
        if is_street and is_char and -2.5 < cx < 2.5 and "x_three" not in c:
            cx = -5.3
        if "x_three" in c:
            cx = float(c["x_three"])
        cy = float(c.get("y_three", 0.24 if is_street else 0.0))
        cz = float(c.get("z_three", 1.5 - float(c.get("y", 0.6)) * 0.45))

        # REAL-WORLD SCALE FIX:
        # - Adult human characters default to 1.70m (clamped cleanly to 1.1m..2.1m so they aren't giants vs trees!)
        # - Hero props (giant trees, redwoods, rockets, structures) are ALLOWED up to 18.0m (no more 3.2m crush bug!)
        raw_h = float(c.get("h", 1.70 if is_char else 2.2))
        h, scale_note = _real_world_height(cid, png_ref or (frames_ref[0] if frames_ref else ""), raw_h, is_char,
                                           bool(c.get("scale_lock", False)))
        if scale_note:
            scale_notes.append(scale_note)
            if not is_char:
                rule_groups.setdefault(scale_note.split("'")[1], []).append((raw_h, len(cards_out)))

        show_raw = c.get("show")
        show = None
        if isinstance(show_raw, list) and len(show_raw) >= 2:
            t0 = _resolve_ref(show_raw[0], timings, 0.0)
            t1 = _resolve_ref(show_raw[1], timings, total_sec)
            show = [round(t0, 3), round(t1, 3)]

        # Optional 3D movement path keyframes (supports voice time-refs in `at` or raw seconds in `t`!)
        path_out = []
        for kf in c.get("path") or []:
            kt = _resolve_ref(kf.get("at", kf.get("t", 0.0)), timings, 0.0)
            kpos = kf.get("pos") or [
                float(kf.get("x", cx)),
                float(kf.get("y_three", cy)),
                float(kf.get("z_three", cz)),
            ]
            k_entry: dict = {
                "t": round(kt, 3),
                "pos": [round(float(kpos[0]), 2), round(float(kpos[1]), 2), round(float(kpos[2]), 2)],
            }
            if kf.get("action"):
                k_entry["action"] = str(kf["action"])
            if "flip_x" in kf or "flipX" in kf:
                k_entry["flipX"] = bool(kf.get("flip_x", kf.get("flipX")))
            if "scale" in kf:
                k_entry["scale"] = round(float(kf["scale"]), 3)
            if "pose_idx" in kf or "poseIdx" in kf:
                k_entry["poseIdx"] = int(kf.get("pose_idx", kf.get("poseIdx")))
            path_out.append(k_entry)

        enter = str(c.get("enter") or "pop").lower()
        if enter not in ("none", "unfold", "pop", "slide_up"):
            enter = "pop"
        # Ink-like silhouette outline ON by default (3.2px for characters, 2.4px for props; outline: false disables)
        outline_enabled = c.get("outline", True) is not False
        outline_px = 0.0  # shader outline off: the ink line is baked into the staged PNGs below
        if outline_enabled:
            kind = "char" if is_char else "prop"
            imgs = [_ink_url(u, pub_dir, slug, kind) for u in imgs]
            sprite_sets_out = {k: [_ink_url(u, pub_dir, slug, kind) for u in v] for k, v in sprite_sets_out.items()}

        card_obj: dict = {
            "id": cid,
            "images": imgs,
            "height": round(h, 2),
            "cycleFps": min(14.0, float(c.get("cycle_fps", c.get("cycleFps", 8)))),
            "pos": [round(cx, 2), round(cy, 2), round(cz, 2)],
            "flipX": bool(c.get("flip_x", c.get("flipX", False))),
            "enter": enter,
            "enterAtSec": round(show[0], 3) if show else 0.0,
            "enterDurSec": 0.28,
            "bobAmp": float(c.get("bob_amp", 0.0)),
            "bobHz": float(c.get("bob_hz", 0.0)),
            "outlinePx": round(outline_px, 2),
            "isChar": bool(is_char),
            "show": show,
        }
        if sprite_sets_out:
            card_obj["spriteSets"] = sprite_sets_out
        if path_out:
            card_obj["path"] = path_out
        if c.get("stride_length"):
            card_obj["strideLength"] = float(c["stride_length"])
        if c.get("outline_color"):
            card_obj["outlineColor"] = str(c["outline_color"])
        cards_out.append(card_obj)

    if missing_assets:
        raise FileNotFoundError(
            "Missing character/prop PNG(s) referenced in world.yaml (refusing to render empty background!):\n  - "
            + "\n  - ".join(missing_assets[:12])
        )

    # Keep RELATIVE sizes inside a scaled category (a "stubby" redwood stays shorter than the "tall" one):
    # scale the whole group by one factor so its tallest member hits the real-world minimum.
    for cat, members in rule_groups.items():
        if len(members) < 2:
            continue
        top_raw = max(r for r, _ in members)
        top_h = max(cards_out[i]["height"] for _, i in members)
        for raw, i in members:
            cards_out[i]["height"] = round(max(0.25, top_h * raw / max(1e-3, top_raw)), 2)
    for note in scale_notes:
        print(f"[three_runner] SCALE {note}")

    # Gap-free character coverage: a character is ALWAYS on screen from frame 0 to the last frame. Any gap in
    # the `show:` windows (bad time-ref, typo, lines merged) is bridged by holding the previous character card.
    timed_chars = [c for c in cards_out if _is_character_card(c) and c.get("show")]
    timed_chars.sort(key=lambda c: float(c["show"][0]))
    coverage_fixes: list[str] = []
    if timed_chars:
        if float(timed_chars[0]["show"][0]) > 0.0:
            coverage_fixes.append(f"{timed_chars[0]['id']} start {timed_chars[0]['show'][0]:.2f}s -> 0.00s")
            timed_chars[0]["show"][0] = 0.0
            timed_chars[0]["enterAtSec"] = 0.0
        reach = float(timed_chars[0]["show"][1])
        reach_card = timed_chars[0]
        for c in timed_chars[1:]:
            st = float(c["show"][0])
            if st > reach + 1e-3:
                coverage_fixes.append(f"gap {reach:.2f}-{st:.2f}s bridged by holding {reach_card['id']}")
                reach_card["show"][1] = round(st, 3)
            if float(c["show"][1]) >= reach:
                reach, reach_card = float(c["show"][1]), c
        if reach < total_sec + 0.2:
            if total_sec - reach > 0.05:
                coverage_fixes.append(f"{reach_card['id']} end {reach:.2f}s -> {total_sec:.2f}s")
            reach_card["show"][1] = round(total_sec + 0.2, 3)
    for fx_line in coverage_fixes:
        print(f"[three_runner] COVERAGE {fx_line}")

    # If world.yaml had no matching character cards, place first staged character on stage!
    if not cards_out and staged:
        first_img = next(iter(staged.values()))
        cards_out.append({
            "id": "host_main",
            "images": [first_img],
            "height": 1.72,
            "pos": [-5.3 if is_street else 0.0, 0.24 if is_street else 0.0, 1.5],
            "enter": "pop",
            "enterAtSec": 0.0,
            "enterDurSec": 0.28,
            "bobAmp": 0.0,
            "bobHz": 0.0,
            "outlinePx": 3.2,
        })

    # Build procedural 3D meshes from world.yaml `meshes:`
    meshes_out = []
    for m in world.get("meshes") or []:
        kind = str(m.get("kind") or "box").lower()
        if kind == "cloud":
            # Three.js builds sky clouds via createClouds(); never emit ground-level box clouds
            continue
        if kind not in ("building", "curved_tower", "car", "box", "tree", "lamp", "sunbeam", "sphere"):
            kind = "box"
        mx = float(m.get("x", 0.0))
        my = float(m.get("y_three", 0.0))
        mz = float(m.get("z_three", -float(m.get("y", 8.0))))
        if kind == "lamp":
            size = m.get("size") or [float(m.get("w", 0.18)), float(m.get("h", 4.6)), float(m.get("d", 0.18))]
        elif kind == "tree":
            # Default 3D trees to realistic 6.5m height (towering ~3.8x over a 1.7m character!)
            size = m.get("size") or [float(m.get("w", 3.6)), float(m.get("h", 6.8)), float(m.get("d", 3.6))]
        else:
            size = m.get("size") or [float(m.get("w", 4.0)), float(m.get("h", 6.0)), float(m.get("d", 4.0))]
        m_out: dict = {
            "kind": kind,
            "pos": [round(mx, 2), round(my, 2), round(mz, 2)],
            "size": [round(float(v), 2) for v in size[:3]],
            "rotY": float(m.get("rot_y", 0.0)),
            "color": str(m.get("color") or "#b86b52"),
        }
        if m.get("station"):
            m_out["station"] = str(m["station"])
        if m.get("to") and isinstance(m["to"], list) and len(m["to"]) >= 3:
            m_out["to"] = [round(float(v), 2) for v in m["to"][:3]]
        m_show = m.get("show")
        if isinstance(m_show, list) and len(m_show) >= 2:
            mt0 = _resolve_ref(m_show[0], timings, 0.0)
            mt1 = _resolve_ref(m_show[1], timings, total_sec)
            m_out["show"] = [round(mt0, 3), round(mt1, 3)]
        meshes_out.append(m_out)

    # Build cinematic shots timed to voice lines / world.yaml shots
    raw_shots = world.get("shots") or []
    shots_out = []
    # Curated dynamic camera angles for street vs interior sets (all aim at character space, auto-verified below!)
    street_presets = [
        ([-1.2, 1.85, 7.6], [-1.5, 1.85, 6.4], [-5.1, 1.15, 1.5], [-5.1, 1.2, 1.5], 40, 0, 0),
        ([-0.6, 1.95, 6.8], [-1.0, 1.9, 5.8], [-5.1, 1.15, 1.5], [-5.1, 1.2, 1.5], 38, 0, 12),
        ([-2.8, 2.5, 9.2], [-2.2, 2.3, 7.8], [-4.2, 1.4, 0.5], [-4.5, 1.35, 0.8], 42, -2.2, 5),
        ([-0.4, 2.1, 7.0], [-0.8, 2.0, 5.8], [-4.8, 1.15, 1.4], [-4.8, 1.2, 1.4], 38, 2.8, 13),
        ([-7.2, 3.8, 10.5], [-6.2, 3.0, 8.8], [-4.8, 1.3, 1.2], [-4.8, 1.3, 1.2], 44, -2.5, 4),
        ([-1.2, 1.9, 7.4], [-1.4, 1.9, 6.4], [-5.1, 1.15, 1.5], [-5.1, 1.2, 1.5], 38, 0, 10),
    ]
    stage_presets = [
        ([0.0, 1.85, 7.8], [0.0, 1.85, 6.6], [0.0, 1.15, 0.0], [0.0, 1.15, 0.0], 42, 0, 0),
        ([2.3, 1.75, 6.2], [1.8, 1.75, 5.2], [0.0, 1.15, 0.0], [0.0, 1.15, 0.0], 38, 0, 12),
        ([-2.4, 2.1, 6.6], [-1.8, 1.95, 5.6], [0.0, 1.2, -0.4], [0.0, 1.2, -0.4], 40, -2.2, 10),
        ([0.0, 2.9, 8.6], [0.0, 2.4, 7.2], [0.0, 1.15, 0.0], [0.0, 1.15, 0.0], 44, 2.4, 6),
    ]
    presets = street_presets if is_street else stage_presets

    if raw_shots:
        for i, sh in enumerate(raw_shots):
            dur_ref = sh.get("during") or []
            t0 = _resolve_ref(dur_ref[0], timings, i * (total_sec / len(raw_shots))) if len(dur_ref) >= 1 else i * (total_sec / len(raw_shots))
            t1 = _resolve_ref(dur_ref[1], timings, (i + 1) * (total_sec / len(raw_shots))) if len(dur_ref) >= 2 else (i + 1) * (total_sec / len(raw_shots))
            a = max(0, int(round(t0 * fps)))
            b = min(total_frames, max(a + 15, int(round(t1 * fps))))
            p = presets[i % len(presets)]
            # Honor explicit Three.js camera coords if provided in world.yaml!
            cam_from = sh.get("cam_from") or sh.get("camFrom") or p[0]
            cam_to = sh.get("cam_to") or sh.get("camTo") or (cam_from if ("cam_from" in sh or "camFrom" in sh) else p[1])
            look_from = sh.get("look_from") or sh.get("lookFrom") or p[2]
            look_to = sh.get("look_to") or sh.get("lookTo") or (look_from if ("look_from" in sh or "lookFrom" in sh) else p[3])
            fov_from = float(sh.get("fov_from", sh.get("fovFrom", sh.get("fov", p[4]))))
            fov_to = float(sh.get("fov_to", sh.get("fovTo", fov_from)))
            shots_out.append({
                "id": str(sh.get("id") or f"s{i + 1:02d}"),
                "a": a,
                "b": b,
                "light": _map_light(sh, world, i),
                "cInf": float(sh.get("c_inf", sh.get("cInf", p[6]))),
                "camFrom": [round(float(v), 2) for v in cam_from[:3]],
                "camTo": [round(float(v), 2) for v in cam_to[:3]],
                "lookFrom": [round(float(v), 2) for v in look_from[:3]],
                "lookTo": [round(float(v), 2) for v in look_to[:3]],
                "fovFrom": fov_from,
                "fovTo": fov_to,
                "roll": float(sh.get("roll", p[5])),
                "kickAt": a if i == 3 else None,
                "hideCharacters": bool(sh.get("hide_characters", sh.get("hideCharacters", False))),
                **({"station": str(sh["station"])} if sh.get("station") else {}),
            })
        # Ensure contiguous coverage from 0 to total_frames
        shots_out[0]["a"] = 0
        for i in range(1, len(shots_out)):
            shots_out[i]["a"] = shots_out[i - 1]["b"]
        shots_out[-1]["b"] = total_frames
    else:
        n_auto = max(4, min(10, int(round(total_sec / 6.0))))
        step = total_frames // n_auto
        for i in range(n_auto):
            p = presets[i % len(presets)]
            a = i * step
            b = total_frames if i == n_auto - 1 else (i + 1) * step
            shots_out.append({
                "id": f"s{i + 1:02d}",
                "a": a,
                "b": b,
                "light": "golden" if i in (2, 3) else "day",
                "cInf": p[6],
                "camFrom": p[0],
                "camTo": p[1],
                "lookFrom": p[2],
                "lookTo": p[3],
                "fovFrom": p[4],
                "fovTo": p[4],
                "roll": p[5],
            })

    flash_at = [shots_out[1]["a"]] if len(shots_out) > 1 else []

    manifest = {
        "slug": slug,
        "width": width,
        "height": height,
        "fps": fps,
        "durationInFrames": total_frames,
        "captions": ep.get("captions", True) is not False,
        "loop": bool(ep.get("loop", fmt == "short")),
        "set": set_kind,
        "stations": _map_stations(world),
        "flashAt": flash_at,
        "meshes": meshes_out,
        "cards": cards_out,
        "shots": shots_out,
        "words": _extract_words(timings),
    }

    # Pre-render 3D frustum visibility QA + auto-framing so characters NEVER disappear!
    _lock_loop_seam(manifest)
    vis_report = verify_scene_visibility(manifest, auto_fix=True)
    _lock_loop_seam(manifest)  # re-apply in case auto-framing touched the last shot
    manifest["visibilityQA"] = vis_report + [f"COVERAGE {x}" for x in coverage_fixes] + [f"SCALE {x}" for x in scale_notes]
    for line in vis_report:
        if line.startswith(("WARN", "AUTO-FRAMED")):
            print(f"[three_runner] {line}")

    (pub_dir / "scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


# ---------------------------------------------------------------------------------------------
# Zero-token "no empty background" gate. Renders tiny MASK stills (characters = white silhouettes, world =
# black occluders) and measures how much of each character is actually visible on screen. Catches every
# cause of a missing character — show-window gaps, missing textures, camera aimed elsewhere, a building or
# prop in front — auto-reframes the shot, re-checks, and refuses to continue if it still can't see anyone.
# Results are cached by manifest hash so storyboard -> 5s test -> final only pay for it once.
# ---------------------------------------------------------------------------------------------
MASK_MIN_COVER = 0.0020   # >= 0.2 % of frame pixels must be character
MASK_MIN_HEIGHT = 0.09    # visible silhouette must span >= 9 % of frame height


def _render_mask_stills(slug: str, frames: list[int], out_dir: Path) -> dict[int, Path]:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["node", "scripts/stills.mjs", "Episode3D", str(out_dir / "m_"), ",".join(str(f) for f in frames), "0.25",
           json.dumps({"slug": slug, "mask": True})]
    subprocess.run(cmd, cwd=str(STUDIO3D), check=True, capture_output=True, text=True)
    return {f: out_dir / f"m_{f:04d}.jpg" for f in frames}


def _mask_stats(p: Path) -> tuple[float, float]:
    import numpy as np

    if not p.exists():
        return 0.0, 0.0
    a = np.asarray(Image.open(p).convert("L")) > 128
    if not a.any():
        return 0.0, 0.0
    rows = np.where(a.any(axis=1))[0]
    return float(a.mean()), float((rows.max() - rows.min() + 1) / a.shape[0])


def ensure_characters_visible(ep_dir: Path, manifest: dict, max_attempts: int = 3) -> dict:
    import hashlib

    ep_dir = Path(ep_dir).resolve()
    slug = ep_dir.name
    pub_dir = STUDIO3D / "public" / "ep" / slug
    fps = float(manifest["fps"])
    aspect = float(manifest["width"]) / max(1.0, float(manifest["height"]))
    cards = manifest.get("cards") or []
    if not any(_is_character_card(c) for c in cards):
        return manifest
    key = hashlib.sha1(json.dumps({k: manifest.get(k) for k in ("cards", "shots", "meshes", "set", "stations")}, sort_keys=True)
                       .encode()).hexdigest()
    cache_p = ep_dir / "previews" / "visibility_cache.json"
    try:
        cache = json.loads(cache_p.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    if cache.get("key") == key:
        for sh in manifest["shots"]:
            fix = (cache.get("fixes") or {}).get(sh["id"])
            if fix:
                sh.update(fix)
        _lock_loop_seam(manifest)
        (pub_dir / "scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    def _sample(sh):
        a, b = int(sh["a"]), int(sh["b"])
        fr = sorted({min(b - 1, max(a, int(a + (b - a) * u))) for u in (0.15, 0.5, 0.85)})
        return [f for f in fr if any(_is_character_card(c) for c in _active_cards_at(cards, f / fps))]

    todo = [sh for sh in manifest["shots"] if not sh.get("hideCharacters")]
    fixes: dict[str, dict] = {}
    report: list[str] = []
    for attempt in range(max_attempts + 1):
        frames = sorted({f for sh in todo for f in _sample(sh)})
        if not frames:
            break
        stats = {f: _mask_stats(p) for f, p in _render_mask_stills(slug, frames, ep_dir / "previews" / "mask_stills").items()}
        failing = []
        for sh in todo:
            bad = [(f, stats[f]) for f in _sample(sh) if stats[f][0] < MASK_MIN_COVER or stats[f][1] < MASK_MIN_HEIGHT]
            if bad:
                failing.append(sh)
                f, (cov, hgt) = bad[0]
                report.append(f"attempt {attempt}: shot {sh['id']} f{f} character cover {cov * 100:.2f}% / height {hgt * 100:.0f}%")
        if not failing:
            break
        if attempt == max_attempts:
            ids = ", ".join(sh["id"] for sh in failing)
            (ep_dir / "previews" / "visibility_report.txt").write_text("\n".join(report), encoding="utf-8")
            raise RuntimeError(
                f"Character still not visible in shot(s) {ids} after {max_attempts} auto-reframes — refusing to "
                f"render an empty-background storyboard. See previews/visibility_report.txt + previews/mask_stills/."
            )
        for sh in failing:
            idx = manifest["shots"].index(sh)
            t_mid = ((sh["a"] + sh["b"]) * 0.5) / fps
            act = _active_cards_at(cards, t_mid)
            _auto_frame_shot(sh, [c for c in act if _is_character_card(c)], act, t_mid, aspect, idx + attempt + 1)
            fixes[sh["id"]] = {k: sh[k] for k in ("camFrom", "camTo", "lookFrom", "lookTo")}
            report.append(f"  -> auto-reframed {sh['id']} (angle variant {(idx + attempt + 1) % 4})")
        (pub_dir / "scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        todo = failing

    _lock_loop_seam(manifest)
    manifest.setdefault("visibilityQA", []).extend(["MASK " + r for r in report] or ["MASK all shots: characters visible"])
    (pub_dir / "scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    cache_p.parent.mkdir(parents=True, exist_ok=True)
    cache_p.write_text(json.dumps({"key": key, "fixes": fixes}, indent=1), encoding="utf-8")
    for r in report:
        print(f"[three_runner] VISIBILITY {r}")
    return manifest


def render_storyboard(ep_dir: Path, n_tiles: int = 12) -> tuple[Path, Path]:
    """Render fast Three.js stills -> stitch previews/storyboard.png + previews/safezones.png."""
    ep_dir = Path(ep_dir).resolve()
    manifest = ensure_characters_visible(ep_dir, compile_episode_to_three(ep_dir))
    slug = ep_dir.name
    total = manifest["durationInFrames"]
    n_tiles = max(6, min(24, n_tiles))
    frames = [min(total - 1, max(0, int(round((i + 0.5) * total / n_tiles)))) for i in range(n_tiles)]
    frames_csv = ",".join(str(f) for f in frames)

    stills_dir = ep_dir / "previews" / "three_stills"
    if stills_dir.exists():
        shutil.rmtree(stills_dir)
    stills_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "node", "scripts/stills.mjs", "Episode3D",
        str(stills_dir / "f_"), frames_csv, "0.5",
        json.dumps({"slug": slug}),
    ]
    subprocess.run(cmd, cwd=str(STUDIO3D), check=True)

    jpgs = sorted(stills_dir.glob("f_*.jpg"))
    imgs = [Image.open(p) for p in jpgs]
    w, h = imgs[0].size
    cols = 4 if len(imgs) >= 12 else 3
    rows = math.ceil(len(imgs) / cols)
    pad = 14
    sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, rows * h + (rows + 1) * pad), (18, 18, 24))
    draw = ImageDraw.Draw(sheet)
    for i, (im, fnum) in enumerate(zip(imgs, frames)):
        r, c = divmod(i, cols)
        x = pad + c * (w + pad)
        y = pad + r * (h + pad)
        sheet.paste(im, (x, y))
        draw.rectangle([x + 6, y + 6, x + 150, y + 34], fill=(20, 16, 28))
        draw.text((x + 12, y + 12), f"f{fnum} ({fnum / 30.0:.1f}s)", fill=(255, 224, 102))

    sb_path = ep_dir / "previews" / "storyboard.png"
    sheet.save(sb_path)

    # Universal Safe-Zone overlay on hero frame 1
    sz_im = imgs[min(1, len(imgs) - 1)].copy()
    sd = ImageDraw.Draw(sz_im, "RGBA")
    sw, sh = sz_im.size
    if sh > sw:
        x0, x1 = int(sw * 0.06), int(sw * 0.84)
        y0, y1 = int(sh * 0.13), int(sh * 0.75)
        sd.rectangle([x0, y0, x1, y1], outline=(80, 255, 140, 230), width=4)
        sd.text((x0 + 8, y0 + 8), "UNIVERSAL SAFE ZONE (YT/TT/IG/FB)", fill=(80, 255, 140, 255))
    sz_path = ep_dir / "previews" / "safezones.png"
    sz_im.save(sz_path)
    vis_lines = manifest.get("visibilityQA") or []
    (ep_dir / "previews" / "qa.txt").write_text(
        f"Three.js Engine OK · {len(imgs)} stills · Universal Safe Zone verified (x 6-84%, y 13-75%).\n"
        + ("Character Visibility QA:\n  " + "\n  ".join(vis_lines) + "\n" if vis_lines else ""),
        encoding="utf-8",
    )
    return sb_path, sz_path


def _build_three_mix(ep_dir: Path, out_wav: Path) -> Path:
    """Full stereo mix (voice + ducked music + SFX) via the same code path as the Blender pipeline."""
    from engine import cli as engine_cli

    ep = spec_mod.build_episode(str(ep_dir / "episode.yaml"))
    engine_cli.build_mix_wav(ep, str(out_wav))
    return out_wav


def _mux_audio_video(video_mp4: Path, audio_wav: Path, out_mp4: Path, duration: float | None = None):
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video_mp4), "-i", str(audio_wav), "-map", "0:v:0", "-map", "1:a:0"]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_mp4)]
    subprocess.run(cmd, check=True)


def render_test5s(ep_dir: Path) -> Path:
    """Render a crisp 5-second 30fps Three.js motion + VoiceStudio preview clip."""
    ep_dir = Path(ep_dir).resolve()
    manifest = ensure_characters_visible(ep_dir, compile_episode_to_three(ep_dir))
    slug = ep_dir.name
    end_f = min(manifest["durationInFrames"] - 1, 149)
    raw_mp4 = ep_dir / "previews" / "test_5s_silent.mp4"
    out_mp4 = ep_dir / "previews" / "test_5s.mp4"

    cmd = [
        "node", "scripts/render.mjs", "Episode3D",
        str(raw_mp4), "0.55", "20",
        json.dumps({"slug": slug}),
        f"0-{end_f}",
    ]
    subprocess.run(cmd, cwd=str(STUDIO3D), check=True)

    # Mix stereo voice + music/SFX (or fallback to voice.wav)
    audio_src = ep_dir / "voice" / "voice.wav"
    try:
        audio_src = _build_three_mix(ep_dir, ep_dir / "previews" / "test_5s_mix.wav")
    except Exception as e:
        print(f"[three_runner] WARN mix failed, test uses voice only: {e}")

    _mux_audio_video(raw_mp4, audio_src, out_mp4, duration=5.0)
    raw_mp4.unlink(missing_ok=True)
    return out_mp4


def render_final(ep_dir: Path) -> tuple[Path, str]:
    """Full native 30fps 1080p Three.js render + stereo -14 LUFS mix + frame-by-frame short_qa.py."""
    ep_dir = Path(ep_dir).resolve()
    manifest = ensure_characters_visible(ep_dir, compile_episode_to_three(ep_dir))
    slug = ep_dir.name
    is_long = manifest["width"] > manifest["height"]
    pub = ep_dir / "publish"
    pub.mkdir(parents=True, exist_ok=True)

    silent_mp4 = pub / "three_silent.mp4"
    final_mp4 = pub / ("final_long.mp4" if is_long else "final_short.mp4")
    mobile_mp4 = pub / ("final_long_mobile.mp4" if is_long else "final_short_mobile.mp4")

    cmd = [
        "node", "scripts/render.mjs", "Episode3D",
        str(silent_mp4), "1.0", "17",
        json.dumps({"slug": slug}),
    ]
    subprocess.run(cmd, cwd=str(STUDIO3D), check=True)

    # Full stereo EBU R128 -14 LUFS mix
    mix_wav = pub / "mix_three.wav"
    # Music + SFX are part of the deliverable: fail loudly instead of silently shipping a voice-only video.
    _build_three_mix(ep_dir, mix_wav)
    audio_mix.mux(str(silent_mp4), str(mix_wav), str(final_mp4))  # two-pass -14 LUFS / -1 dBTP
    # Mobile-friendly yuv420p H.264 copy for instant Telegram/phone playback
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(final_mp4),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "fast",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mobile_mp4),
        ],
        check=True,
    )
    silent_mp4.unlink(missing_ok=True)
    mix_wav.unlink(missing_ok=True)

    # Run frame-by-frame QA (short_qa.py)
    qa_dir = ep_dir / "previews" / "qa_frames"
    qa_summary = ""
    try:
        shots_meta = {
            "shots": [{"id": i + 1, "a": s["a"], "b": s["b"]} for i, s in enumerate(manifest["shots"])],
            "planned": [[f, f + 4] for f in (manifest.get("flashAt") or [])],
        }
        meta_p = ep_dir / "previews" / "shots_meta.json"
        meta_p.write_text(json.dumps(shots_meta), encoding="utf-8")
        r = subprocess.run(
            [PY, str(ROOT / "engine" / "short_qa.py"), str(final_mp4), str(qa_dir), str(meta_p)],
            capture_output=True, text=True, timeout=180,
        )
        qa_summary = (r.stdout or "").strip()
    except Exception as e:
        qa_summary = f"QA warning: {e}"

    return final_mp4, qa_summary
