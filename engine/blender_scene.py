"""Headless Blender (bpy) script for Channel 2 3D/2.5D paper-cut worlds.

Supports:
- EEVEE (fast Metal GPU soft shadows + raytracing) and Cycles
- Layered matte cardstock shader with procedural paper-fiber normal bump
- Living cards (camera-facing yaw, subtle paper breath sway, 3D move paths, visibility ranges)
- Animated camera paths + focal length zoom + Depth of Field (DOF)
- Floating paper dust motes, glowing 3D paper tubes/beams, animated light & world keys
- Partial frame rendering (`only: [1, 15, ...]`) for instant --stills storyboards
"""
import json
import math
import random
import sys

import bpy
import mathutils as mu

spec_path = sys.argv[sys.argv.index('--') + 1]
with open(spec_path, encoding='utf-8') as _f:
    spec = json.load(_f)


def hexcol(h, a=1.0):
    s = h.lstrip('#')
    return tuple((int(s[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (a,)


def paper_bump(nt, strength=0.06, scale=170):
    tex = nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = scale
    tex.inputs['Detail'].default_value = 6.0
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height'])
    return bump


def card_material(png, emit=0.0, bump=0.06):
    m = bpy.data.materials.new('paper')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.92
    img = nt.nodes.new('ShaderNodeTexImage')
    img.image = bpy.data.images.load(png)
    img.interpolation = 'Cubic'
    nt.links.new(img.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(img.outputs['Alpha'], bsdf.inputs['Alpha'])
    if emit:
        nt.links.new(img.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emit
    if bump:
        nt.links.new(paper_bump(nt, bump).outputs['Normal'], bsdf.inputs['Normal'])
    for attr, val in (('blend_method', 'HASHED'), ('surface_render_method', 'DITHERED')):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    return m, bsdf


def make_card(c):
    w, h = float(c['w']), float(c['h'])
    me = bpy.data.meshes.new(c['name'])
    me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    uvs = [(1, 0), (0, 0), (0, 1), (1, 1)] if c.get('flip_x') else [(0, 0), (1, 0), (1, 1), (0, 1)]
    for i, lp in enumerate(me.loops):
        uv.data[i].uv = uvs[lp.vertex_index]
    mat, bsdf = card_material(c['png'], c.get('emit', 0.0), c.get('bump', 0.06))
    me.materials.append(mat)
    ob = bpy.data.objects.new(c['name'], me)
    bpy.context.collection.objects.link(ob)
    ob.location = (c['x'], c['y'], c['z'])
    ob.rotation_euler = (math.radians(c.get('tilt', 0.0)), 0.0, math.radians(c.get('yaw', 0.0)))
    ob.visible_shadow = c.get('shadow', True)
    if c.get('emit_keys'):
        bsdf.inputs['Emission Color'].default_value = hexcol(c.get('emit_color', '#FFE5A0'))
        for fr_, val in c['emit_keys']:
            bsdf.inputs['Emission Strength'].default_value = float(val)
            bsdf.inputs['Emission Strength'].keyframe_insert('default_value', frame=int(fr_))
    return ob


def _ease_val(u, mode='smooth'):
    u = min(1.0, max(0.0, float(u)))
    if mode in (False, 'linear'):
        return u
    if mode in ('snap', 'out', 'punch'):
        return 1.0 - (1.0 - u) ** 3
    if mode == 'whip':
        return u * u * u * (u * (6.0 * u - 15.0) + 10.0)
    if mode == 'in':
        return u * u * u
    return u * u * (3.0 - 2.0 * u)


def _path_at(keys, f, ease='smooth'):
    if f <= keys[0][0]:
        return list(keys[0][1])
    for (fa, va), (fb, vb) in zip(keys, keys[1:]):
        if f <= fb:
            u = (f - fa) / max(1e-6, fb - fa)
            u = _ease_val(u, ease)
            return [a + (b - a) * u for a, b in zip(va, vb)]
    return list(keys[-1][1])


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
eng = spec.get('engine', 'EEVEE')
if eng == 'CYCLES':
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = int(spec.get('samples', 48))
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        sc.cycles.device = 'GPU'
    except Exception:
        pass
else:
    for ename in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = ename
            break
        except TypeError:
            continue
    ee = sc.eevee
    for attr, val in (
        ('taa_render_samples', int(spec.get('samples', 32))),
        ('use_shadows', True),
        ('use_raytracing', True),
        ('use_soft_shadows', True),
        ('shadow_ray_count', 2),
    ):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass

sc.render.resolution_x, sc.render.resolution_y = int(spec['size'][0]), int(spec['size'][1])
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.view_settings.view_transform = 'Standard'
fps = int(spec.get('fps', 15))
sc.render.fps = fps

# Cards
CARDS = [(c, make_card(c)) for c in spec.get('cards', [])]

# Lights
for L in spec.get('lights', []):
    ltype = L.get('type', 'AREA')
    bpy.ops.object.light_add(type=ltype, location=L['at'])
    ob = bpy.context.object
    ob.data.energy = float(L.get('energy', 300))
    ob.data.color = hexcol(L.get('color', '#FFFFFF'))[:3]
    if ltype == 'AREA':
        ob.data.size = float(L.get('size', 3.5))
    elif ltype == 'SPOT':
        ob.data.spot_size = math.radians(float(L.get('cone', 65)))
        ob.data.spot_blend = float(L.get('blend', 0.45))
        if hasattr(ob.data, 'shadow_soft_size'):
            ob.data.shadow_soft_size = float(L.get('size', 1.5)) * 0.4
    if 'aim' in L:
        t = bpy.data.objects.new('aim', None)
        bpy.context.collection.objects.link(t)
        t.location = L['aim']
        con = ob.constraints.new('TRACK_TO')
        con.target = t
        con.track_axis = 'TRACK_NEGATIVE_Z'
        con.up_axis = 'UP_Y'
    if L.get('keys'):
        for k in L['keys']:
            fr_, en = int(k[0]), float(k[1])
            ob.data.energy = en
            ob.data.keyframe_insert('energy', frame=fr_)
            if len(k) > 2:
                ob.data.color = hexcol(k[2])[:3]
                ob.data.keyframe_insert('color', frame=fr_)

# World + optional atmospheric depth fog
w = bpy.data.worlds.new('world')
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes['Background']
bg.inputs['Color'].default_value = hexcol(spec.get('world', '#111626'))
bg.inputs['Strength'].default_value = float(spec.get('world_strength', 0.7))

# Optional floating paper dust motes (adds tactile miniature atmosphere)
n_frames = int(spec.get('frames', 1))
if spec.get('dust', True):
    rnd = random.Random(2026)
    dust_mat = bpy.data.materials.new('dust')
    dust_mat.use_nodes = True
    dbsdf = dust_mat.node_tree.nodes['Principled BSDF']
    dbsdf.inputs['Base Color'].default_value = hexcol('#FFF4D2')
    dbsdf.inputs['Emission Color'].default_value = hexcol('#FFE4A0')
    dbsdf.inputs['Emission Strength'].default_value = 1.6
    cx0 = float(spec.get('dust_center_x', 0.0))
    for i in range(int(spec.get('dust_count', 18))):
        r = rnd.uniform(0.018, 0.042)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r)
        orb = bpy.context.object
        orb.data.materials.append(dust_mat)
        orb.visible_shadow = False
        bx = cx0 + rnd.uniform(-4.5, 4.5)
        by = rnd.uniform(-1.5, 3.5)
        bz = rnd.uniform(-1.8, 3.0)
        dx = rnd.uniform(-0.35, 0.35)
        dz = rnd.uniform(0.15, 0.55)
        for f in (1, max(2, n_frames)):
            u = (f - 1) / max(1, n_frames - 1)
            orb.location = (bx + dx * u, by, bz + dz * u)
            orb.keyframe_insert('location', frame=f)

# Tubes / wires / beams
for t in spec.get('tubes', []):
    a, b = mu.Vector(t['a']), mu.Vector(t['b'])
    d = (b - a).normalized()
    u = d.cross(mu.Vector((0, 0, 1))) if abs(d.z) < 0.9 else d.cross(mu.Vector((1, 0, 0)))
    u.normalize()
    v = d.cross(u)
    r, seg = float(t.get('r', 0.12)), int(t.get('seg', 16))
    r2 = float(t.get('r2', r))
    angs = [2.0 * math.pi * i / seg for i in range(seg)]
    verts, faces = [], []
    for e, rr in ((a, r), (b, r2)):
        for ang in angs:
            verts.append(tuple(e + (u * math.cos(ang) + v * math.sin(ang)) * rr))
    k = len(angs)
    for i in range(k):
        j = (i + 1) % k
        faces.append((i, j, k + j, k + i))
    me = bpy.data.meshes.new('tube')
    me.from_pydata(verts, [], faces)
    m = bpy.data.materials.new('tube_mat')
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = hexcol(t.get('color', '#E9A825'))
    bsdf.inputs['Roughness'].default_value = 0.75
    if t.get('emit'):
        bsdf.inputs['Emission Color'].default_value = hexcol(t.get('emit_color', t.get('color', '#E9A825')))
        bsdf.inputs['Emission Strength'].default_value = float(t['emit'])
    me.materials.append(m)
    ob = bpy.data.objects.new('tube', me)
    bpy.context.collection.objects.link(ob)

# Camera + Track-To + DOF
cm = spec['cam']
bpy.ops.object.camera_add()
cam = bpy.context.object
sc.camera = cam
_init_lens = cm.get('lens', 34)
cam.data.lens = float(_init_lens[0] if isinstance(_init_lens, list) else _init_lens)
cam.data.clip_end = float(cm.get('clip_end', 500))
tgt = bpy.data.objects.new('cam_target', None)
bpy.context.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO')
con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'

if cm.get('dof'):
    dof = cm['dof']
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = float(dof.get('fstop', 3.2))
    ft = bpy.data.objects.new('dof_focus', None)
    bpy.context.collection.objects.link(ft)
    ft.location = dof.get('focus', [0.0, 0.8, 0.2])
    cam.data.dof.focus_object = ft

sc.frame_start, sc.frame_end = 1, n_frames
P = cm.get('path')
c0 = cm.get('from') or (P[0][1] if P else [0, -8, 0.8])
c1 = cm.get('to', c0)
t0 = cm.get('look') or (P[0][2] if P else [0, 1, 0.4])
t1 = cm.get('look_to', t0)
lens_cfg = cm.get('lens', 34)
ease_mode = cm.get('ease', 'snap')
handheld = float(cm.get('handheld', 0.035))
arc_deg = float(cm.get('arc_deg', 0.0))
roll_cfg = cm.get('roll', 0.0)
use_roll = (isinstance(roll_cfg, list) and any(abs(float(v)) > 0.01 for v in roll_cfg)) or (
    not isinstance(roll_cfg, list) and abs(float(roll_cfg)) > 0.01
)
if use_roll:
    cam.constraints.remove(con)

cam_pos = []
for f in range(n_frames):
    u_lin = f / max(1, n_frames - 1)
    u = _ease_val(u_lin, ease_mode)
    if P:
        loc = _path_at([[k[0], k[1]] for k in P], f + 1, ease=ease_mode)
        look = _path_at([[k[0], k[2]] for k in P], f + 1, ease=ease_mode)
        if any(len(k) > 3 for k in P):
            cam.data.lens = _path_at([[k[0], [k[3] if len(k) > 3 else 34]] for k in P], f + 1, ease=ease_mode)[0]
            cam.data.keyframe_insert('lens', frame=f + 1)
    else:
        loc = [a + (b - a) * u for a, b in zip(c0, c1)]
        look = [a + (b - a) * u for a, b in zip(t0, t1)]
        if isinstance(lens_cfg, list) and len(lens_cfg) == 2:
            cam.data.lens = lens_cfg[0] + (lens_cfg[1] - lens_cfg[0]) * u
            cam.data.keyframe_insert('lens', frame=f + 1)

    # Optional parallax orbit arc around look target (reference-video 3D depth swing)
    if abs(arc_deg) > 0.05:
        ang = math.radians(arc_deg * (u - 0.5))
        dx, dy = loc[0] - look[0], loc[1] - look[1]
        ca, sa = math.cos(ang), math.sin(ang)
        loc = [look[0] + dx * ca - dy * sa, look[1] + dx * sa + dy * ca, loc[2]]

    # Subtle organic handheld drift so shots feel alive like animated cinema
    if handheld > 0.001 and n_frames > 1:
        t_s = f / max(1, fps)
        loc = [
            loc[0] + handheld * math.sin(t_s * 1.45 + 0.3),
            loc[1] + handheld * 0.45 * math.cos(t_s * 1.15),
            loc[2] + handheld * 0.7 * math.sin(t_s * 1.9 + 1.1),
        ]

    cam.location = loc
    tgt.location = look
    cam_pos.append(loc)
    cam.keyframe_insert('location', frame=f + 1)
    tgt.keyframe_insert('location', frame=f + 1)
    if use_roll:
        rdeg = (
            float(roll_cfg[0]) + (float(roll_cfg[1]) - float(roll_cfg[0])) * u
            if isinstance(roll_cfg, list) and len(roll_cfg) == 2
            else float(roll_cfg)
        )
        direction = mu.Vector(look) - mu.Vector(loc)
        rot_q = direction.to_track_quat('-Z', 'Y') @ mu.Quaternion((0.0, 0.0, 1.0), math.radians(rdeg))
        cam.rotation_euler = rot_q.to_euler()
        cam.keyframe_insert('rotation_euler', frame=f + 1)

# Living card animation (stop-motion sprite cycling + movement + stride bob + exact visibility)
for c, ob in CARDS:
    has_cycle = int(c.get('cycle_len', 1)) > 1
    if not any(k in c for k in ('face', 'sway', 'move', 'show', 'bob')) and not has_cycle:
        continue
    base_yaw = math.radians(float(c.get('yaw', 0.0)))
    cycle_len = int(c.get('cycle_len', 1))
    cycle_idx = int(c.get('cycle_idx', 0))
    cycle_fps = float(c.get('cycle_fps', 6.0))
    bob_amp = float(c.get('bob', 0.0))
    show_rng = c.get('show')
    a_, b_ = (int(show_rng[0]), int(show_rng[1])) if show_rng else (1, n_frames)

    for f in range(n_frames):
        fi = f + 1
        visible = (a_ <= fi <= b_)
        if has_cycle:
            active_idx = int(math.floor((f / max(1, fps)) * cycle_fps)) % cycle_len
            visible = visible and (active_idx == cycle_idx)

        if show_rng or has_cycle:
            ob.hide_render = not visible
            ob.keyframe_insert('hide_render', frame=fi)

        if not visible and (show_rng or has_cycle) and fi > 1 and fi < n_frames:
            continue

        if c.get('move'):
            x, y, z = _path_at(c['move'], fi, ease=c.get('move_ease', 'linear' if c.get('linear') else 'smooth'))
        else:
            x, y, z = float(c['x']), float(c['y']), float(c['z'])
        if bob_amp > 0.001:
            z += bob_amp * abs(math.sin((f / max(1, fps)) * math.pi * cycle_fps * 0.5 + float(c.get('phase', 0.0))))
        ob.location = (x, y, z)
        yaw = base_yaw
        if c.get('face'):
            cx_, cy_, _ = cam_pos[f]
            want = math.atan2(cx_ - x, -(cy_ - y))
            cap = math.radians(float(c.get('face_max', 25.0)))
            yaw += max(-cap, min(cap, float(c['face']) * want))
        lean = 0.0
        if c.get('sway'):
            lean = math.radians(float(c['sway'])) * math.sin(fi / max(1, fps) * 2.4 + float(c.get('phase', 0.0)))
        ob.rotation_euler = (math.radians(float(c.get('tilt', 0.0))), lean, yaw)
        ob.keyframe_insert('location', frame=fi)
        ob.keyframe_insert('rotation_euler', frame=fi)

# Render frames
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
out_path = spec['out']
only = spec.get('only')

if n_frames == 1 and out_path.endswith('.png'):
    sc.frame_set(1)
    sc.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
elif only:
    for f in only:
        fi = max(1, min(n_frames, int(f)))
        sc.frame_set(fi)
        sc.render.filepath = f'{out_path}/f_{fi:04d}.png'
        bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = f'{out_path}/f_'
    bpy.ops.render.render(animation=True)
