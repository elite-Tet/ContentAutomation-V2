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
    # Physical cardstock thickness (Solidify) for upright hero/prop cutouts
    thick = float(c.get('thickness', 0.0))
    if thick > 0.001:
        mod = ob.modifiers.new('Cardstock', 'SOLIDIFY')
        mod.thickness = thick
        mod.offset = 0.0
    if c.get('emit_keys'):
        bsdf.inputs['Emission Color'].default_value = hexcol(c.get('emit_color', '#FFE5A0'))
        for fr_, val in c['emit_keys']:
            bsdf.inputs['Emission Strength'].default_value = float(val)
            bsdf.inputs['Emission Strength'].keyframe_insert('default_value', frame=int(fr_))
    return ob


def _paper_mat(name, color_hex, roughness=0.88, metallic=0.0, emit=0.0, emit_hex=None, bump=0.05):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = hexcol(color_hex)
    bsdf.inputs['Roughness'].default_value = float(roughness)
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = float(metallic)
    if emit > 0.001:
        bsdf.inputs['Emission Color'].default_value = hexcol(emit_hex or color_hex)
        bsdf.inputs['Emission Strength'].default_value = float(emit)
    if bump > 0.001:
        nt.links.new(paper_bump(nt, bump, scale=140).outputs['Normal'], bsdf.inputs['Normal'])
    return m


def _add_box_obj(name, loc, dims, mat, rot=(0, 0, 0), shadow=True, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = dims
    ob.rotation_euler = rot
    ob.data.materials.append(mat)
    ob.visible_shadow = shadow
    if bevel > 0.001:
        bm = ob.modifiers.new('Bevel', 'BEVEL')
        bm.width = bevel
        bm.segments = 2
    return ob


def build_3d_meshes(meshes_cfg, n_frames, fps):
    """Build real 3D miniature paper-diorama architecture & environmental props in Blender."""
    for idx, m in enumerate(meshes_cfg or []):
        kind = m.get('kind', 'box')
        x, y, z = float(m.get('x', 0.0)), float(m.get('y', 0.0)), float(m.get('z', -2.6))
        show_rng = m.get('show')
        created = []

        if kind == 'box':
            w, d, h = float(m.get('w', 2.0)), float(m.get('d', 2.0)), float(m.get('h', 1.0))
            mat = _paper_mat(
                f'm_box_{idx}', m.get('color', '#D8CEB8'),
                roughness=m.get('roughness', 0.88), metallic=m.get('metallic', 0.0),
                emit=m.get('emit', 0.0), bump=m.get('bump', 0.05),
            )
            ob = _add_box_obj(
                m.get('id', f'box_{idx}'), (x, y, z + h / 2.0), (w, d, h), mat,
                rot=(math.radians(m.get('tilt', 0.0)), 0.0, math.radians(m.get('yaw', 0.0))),
                shadow=bool(m.get('shadow', True)), bevel=float(m.get('bevel', 0.02)),
            )
            created.append(ob)

        elif kind == 'building':
            w, d, h = float(m.get('w', 4.5)), float(m.get('d', 4.0)), float(m.get('h', 8.0))
            wall_m = _paper_mat(f'b_wall_{idx}', m.get('color', '#D6C9B2'), bump=0.06)
            roof_m = _paper_mat(f'b_roof_{idx}', m.get('roof_color', '#6A5B52'), bump=0.07)
            win_m = _paper_mat(
                f'b_win_{idx}', m.get('window_color', '#86B6D8'),
                roughness=0.28, emit=float(m.get('window_emit', 0.22)),
                emit_hex=m.get('window_color', '#FFF1C2'), bump=0.01,
            )
            created.append(_add_box_obj(f'bldg_{idx}', (x, y, z + h / 2.0), (w, d, h), wall_m, bevel=0.04))
            created.append(_add_box_obj(f'bldg_roof_{idx}', (x, y, z + h + 0.16), (w + 0.25, d + 0.25, 0.32), roof_m, bevel=0.03))
            # Recessed miniature paper windows on front (-y) face
            cols = max(2, int(w / 1.45))
            rows = max(2, int((h - 1.4) / 1.65))
            for r_i in range(rows):
                wz = z + 1.4 + r_i * ((h - 2.0) / max(1, rows))
                for c_i in range(cols):
                    wx = x - w * 0.36 + c_i * (w * 0.72 / max(1, cols - 1))
                    created.append(_add_box_obj(
                        f'bwin_{idx}_{r_i}_{c_i}', (wx, y - d / 2.0 - 0.02, wz),
                        (0.62, 0.08, 0.92), win_m, shadow=False,
                    ))

        elif kind == 'curved_tower':
            # Real 3D concave curved glass skyscraper (e.g. 20 Fenchurch St Walkie-Talkie)
            w_bot = float(m.get('w_bot', 5.4))
            w_top = float(m.get('w_top', 7.4))
            d_base = float(m.get('d', 4.4))
            h = float(m.get('h', 21.0))
            curve_depth = float(m.get('curve_depth', 1.35))
            segs_x, segs_z = 12, 16
            verts, faces = [], []
            for iz in range(segs_z + 1):
                uz = iz / segs_z
                cur_z = z + uz * h
                cur_w = w_bot + (w_top - w_bot) * (uz ** 1.15)
                # Vertical concave dip + horizontal concave bowl on south (-y) face
                v_dip = math.sin(uz * math.pi) * (curve_depth * 0.55)
                for ix in range(segs_x + 1):
                    ux = (ix / segs_x) * 2.0 - 1.0  # -1..+1
                    h_dip = (1.0 - ux * ux) * (curve_depth * 0.75)
                    vx = x + ux * (cur_w / 2.0)
                    vy = y - d_base / 2.0 + v_dip + h_dip
                    verts.append((vx, vy, cur_z))
            row_n = segs_x + 1
            for iz in range(segs_z):
                for ix in range(segs_x):
                    a = iz * row_n + ix
                    faces.append((a, a + 1, a + row_n + 1, a + row_n))
            g_me = bpy.data.meshes.new(f'ct_glass_{idx}')
            g_me.from_pydata(verts, [], faces)
            glass_m = _paper_mat(
                f'ct_glass_mat_{idx}', m.get('glass_color', '#B7DCEB'),
                roughness=0.14, metallic=0.35, emit=float(m.get('glass_emit', 0.35)),
                emit_hex='#FFF2C6', bump=0.015,
            )
            g_me.materials.append(glass_m)
            g_ob = bpy.data.objects.new(f'ct_glass_{idx}', g_me)
            bpy.context.collection.objects.link(g_ob)
            created.append(g_ob)
            # Solid matte cardstock structural core cleanly behind the concave glass bowl (never pokes through!)
            core_m = _paper_mat(f'ct_core_{idx}', m.get('color', '#E5DEC9'), bump=0.05)
            created.append(_add_box_obj(
                f'ct_core_{idx}', (x, y + curve_depth + 0.55, z + h / 2.0),
                (w_bot * 0.94, d_base * 0.78, h * 0.99), core_m, bevel=0.06,
            ))
            # Optional 3D horizontal sunshade fins (brise-soleil fix!)
            if m.get('fins'):
                fin_m = _paper_mat(f'ct_fin_{idx}', m.get('fin_color', '#EDE6D6'), bump=0.04)
                n_fins = int(m.get('fin_count', 18))
                for fi in range(1, n_fins):
                    uz = fi / n_fins
                    fz = z + uz * (h * 0.94)
                    fw = w_bot + (w_top - w_bot) * (uz ** 1.15)
                    fy = y - d_base / 2.0 + math.sin(uz * math.pi) * (curve_depth * 0.5)
                    created.append(_add_box_obj(f'ct_fin_{idx}_{fi}', (x, fy, fz), (fw, 0.42, 0.14), fin_m))

        elif kind == 'lamp':
            h = float(m.get('h', 4.4))
            pole_m = _paper_mat(f'lamp_pole_{idx}', '#353B48', roughness=0.65, bump=0.03)
            bulb_m = _paper_mat(f'lamp_bulb_{idx}', '#FFF0B8', roughness=0.2, emit=float(m.get('emit', 2.2)), emit_hex='#FFE08A', bump=0.0)
            bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.08, depth=h, location=(x, y, z + h / 2.0))
            p_ob = bpy.context.object
            p_ob.data.materials.append(pole_m)
            created.append(p_ob)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.26, location=(x, y, z + h + 0.18))
            b_ob = bpy.context.object
            b_ob.data.materials.append(bulb_m)
            b_ob.visible_shadow = False
            created.append(b_ob)

        elif kind == 'tree':
            h = float(m.get('h', 4.6))
            trunk_m = _paper_mat(f'tree_t_{idx}', '#6E513D', bump=0.07)
            leaf_m = _paper_mat(f'tree_l_{idx}', m.get('color', '#5B8C5A'), bump=0.08)
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.18, depth=h * 0.42, location=(x, y, z + h * 0.21))
            t_ob = bpy.context.object
            t_ob.data.materials.append(trunk_m)
            created.append(t_ob)
            for tier, (rz, rr, th) in enumerate(((0.45, 1.15, 1.7), (0.68, 0.90, 1.5), (0.86, 0.60, 1.2))):
                bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=rr * (h / 4.6), depth=th * (h / 4.6), location=(x, y, z + h * rz))
                c_ob = bpy.context.object
                c_ob.data.materials.append(leaf_m)
                created.append(c_ob)

        elif kind == 'cloud':
            sc_c = float(m.get('scale', 1.0))
            drift = float(m.get('drift_x', 0.8))
            c_mat = _paper_mat(f'cloud_m_{idx}', '#FAF7EE', roughness=0.95, emit=0.35, bump=0.04)
            for pi, (ox, oz, rx, rz) in enumerate(((-1.3, 0.0, 1.2, 0.65), (0.0, 0.35, 1.55, 0.85), (1.35, -0.05, 1.15, 0.60))):
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x + ox * sc_c, y, z + oz * sc_c))
                cl = bpy.context.object
                cl.scale = (rx * sc_c, 0.45 * sc_c, rz * sc_c)
                cl.data.materials.append(c_mat)
                cl.visible_shadow = False
                if abs(drift) > 0.01 and n_frames > 1:
                    cl.location = (x + ox * sc_c, y, z + oz * sc_c)
                    cl.keyframe_insert('location', frame=1)
                    cl.location = (x + ox * sc_c + drift * (n_frames / max(1, fps)), y, z + oz * sc_c)
                    cl.keyframe_insert('location', frame=n_frames)
                created.append(cl)

        if show_rng and created:
            a_, b_ = int(show_rng[0]), int(show_rng[1])
            for ob in created:
                for fi in range(1, n_frames + 1):
                    ob.hide_render = not (a_ <= fi <= b_)
                    ob.keyframe_insert('hide_render', frame=fi)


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

# Real 3D Miniature Blender Environment & Prop Meshes
build_3d_meshes(spec.get('meshes', []), int(spec.get('frames', 1)), fps)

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
    if t.get('show'):
        a_, b_ = int(t['show'][0]), int(t['show'][1])
        for fi in range(1, n_frames + 1):
            ob.hide_render = not (a_ <= fi <= b_)
            ob.keyframe_insert('hide_render', frame=fi)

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

def _spring_overshoot(u):
    """Tactile paper-craft overshoot curve: 0 -> 1.12 -> 1.0 settle (anticipation + follow-through)."""
    u = min(1.0, max(0.0, float(u)))
    if u >= 1.0:
        return 1.0
    return 1.0 + 0.14 * math.sin(u * math.pi * 1.5) * ((1.0 - u) ** 0.7) - (1.0 - u) ** 3


# Living card animation (stop-motion sprite cycling + physical paper unfold/pop + movement + exact visibility)
for c, ob in CARDS:
    has_cycle = int(c.get('cycle_len', 1)) > 1
    enter_anim = str(c.get('enter', '') or '').strip().lower()
    enter_len = max(2, int(c.get('enter_frames', 8)))
    if not any(k in c for k in ('face', 'sway', 'move', 'show', 'bob')) and not has_cycle and not enter_anim:
        continue
    base_yaw = math.radians(float(c.get('yaw', 0.0)))
    base_tilt = math.radians(float(c.get('tilt', 0.0)))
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

        # Physical paper entrance animation (`unfold`, `pop`, `slide_up`) synced to `show` start frame `a_`
        extra_tilt = 0.0
        sc_xyz = (1.0, 1.0, 1.0)
        if enter_anim and fi >= a_:
            eu = min(1.0, (fi - a_) / float(enter_len))
            if enter_anim == 'unfold':
                k = _spring_overshoot(eu)
                extra_tilt = math.radians(-86.0 * (1.0 - k))
            elif enter_anim == 'pop':
                k = max(0.02, _spring_overshoot(eu))
                sc_xyz = (k, 1.0, k)
            elif enter_anim == 'slide_up':
                k = _ease_val(eu, 'snap')
                z -= float(c.get('h', 2.0)) * 0.85 * (1.0 - k)

        ob.location = (x, y, z)
        ob.scale = sc_xyz
        yaw = base_yaw
        if c.get('face'):
            cx_, cy_, _ = cam_pos[f]
            want = math.atan2(cx_ - x, -(cy_ - y))
            cap = math.radians(float(c.get('face_max', 25.0)))
            yaw += max(-cap, min(cap, float(c['face']) * want))
        lean = 0.0
        if c.get('sway'):
            lean = math.radians(float(c['sway'])) * math.sin(fi / max(1, fps) * 2.4 + float(c.get('phase', 0.0)))
        ob.rotation_euler = (base_tilt + extra_tilt, lean, yaw)
        ob.keyframe_insert('location', frame=fi)
        ob.keyframe_insert('rotation_euler', frame=fi)
        if enter_anim == 'pop':
            ob.keyframe_insert('scale', frame=fi)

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
