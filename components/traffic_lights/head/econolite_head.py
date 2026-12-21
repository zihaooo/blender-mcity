"""Mesh of Mcity's 3-section traffic-signal head (Econolite 12 in polycarbonate), for rendering, per camera, which part of
each lens shows past its tunnel visor and how a lit lamp lights its visor (sim manager, 2026-12-10).

The housing and top mount come from Mcity's own digital twin (head type s001, MIT licence; data/traffic_lights/mcity_twin/,
see its README): 14 in sections, lens spacing 0.3556 m, the faceted back. Its visors (0.236 m, untilted, 60 deg slot)
and lenses are replaced by Econolite's: polycarbonate tunnel visor 106-1001-0XX, 10 in long, tilted at least 3 deg down,
0.10 in wall, flat black inside (Econolite visor datasheet 08.2022), with a straight-sided slot along the whole bottom
(the user's photos, 2026-12-10). Visor inner radius and slot angle were measured by fitting this mesh to the user's
phone photos (one from below-front, two from straight below; scratchpad measure/fit_photos.py, 2026-12-10): inner radius
0.146, slot 52.5 deg, length 0.27 m. Tilt is Econolite's 3 deg (the photos fit -4 and +3 equally); housing depth is
Econolite's 6.6 in. Lens (user's photos + GE VLA2 datasheet, 2026-12-10): the LED module's polycarbonate shell, 275 mm
across, a 64 mm half-ellipse dome whose tip is 4.7 cm in front of the door face, glossy outside over staggered pillow
facets 4.65 mm apart; the uneven look in the photos (a bright oval) is the sky mirrored in the dome through the visor.

Head frame (metres): origin = the middle lens centre on the door face; x = out of the face (the facing), y = to the right
as seen from the front, z = up. head_recolour.py's "across" axis (facing turned 90 deg clockwise seen from above) is -y.

Writes <out>.blend (materials; each lamp's lit disc has emission strength 0, set it to light that lamp), <out>.npz
(triangles per part in the head frame: <part>_V, <part>_F; 'parts'; 'params' as JSON) and <out>.glb; --preview also
renders check views into <out>_preview/.

Run on the workstation: ~/.local/bin/blender -b --factory-startup --python econolite_head.py -- [--flags]   (--help)"""
import argparse, json, math, os, sys
import numpy as np
import bpy
import bmesh

from pathlib import Path
_REPO = str(Path(__file__).resolve().parents[3])        # the mcity-rec checkout this file sits in (workstation or lh mirror)
REPO = _REPO
ap = argparse.ArgumentParser(prog='econolite_head.py', description=__doc__.split('\n\n')[0])
ap.add_argument('--twin-usd', default=f'{REPO}/data/traffic_lights/mcity_twin/SM_McityTrafficLight_s001_ID_861.usdc')
ap.add_argument('--out', default=f'{REPO}/outputs/sim/traffic_lights/meshes/econolite_3x12')
ap.add_argument('--visor-length', type=float, default=0.27, help='m along the visor axis, door face to mouth (measured 0.267-0.272 '
                'from the user\'s three phone photos, 2026-12-10; Econolite lists the PC tunnel visor as 10 in = 0.254)')
ap.add_argument('--visor-tilt', type=float, default=3.0, help='deg down (Econolite: at least 3; the photos fit -4 and +3 equally)')
ap.add_argument('--housing-depth', type=float, default=0.168, help='m behind the door face (Econolite 12 in PC: 6.6 in; the twin '
                'housing, 0.201, is scaled to it: the photos and our Gaussian model both show it shallower than the twin)')
ap.add_argument('--visor-inner-radius', type=float, default=0.146, help='m (measured 0.145-0.148 by fitting this mesh to the '
                'user\'s three phone photos, 2026-12-10; stable for focal lengths 3000-9000 px)')
ap.add_argument('--visor-wall', type=float, default=0.00254, help='m (Econolite PC visor: 0.10 in)')
ap.add_argument('--slot-angle', type=float, default=52.5, help='deg of the bottom left open, centred straight down '
                '(measured 52.3-52.7 = 0.13 m across from the same photo fits; MDOT 921.03 allows at most 70)')
ap.add_argument('--lens-diameter', type=float, default=0.275, help='m, the LED module\'s lit front shell (GE VLA2 12 in: 10.8 in = 275 mm)')
ap.add_argument('--lens-skirt', type=float, default=-0.017, help='m from the door face to the shell\'s rim (negative: behind it). The photos fix only the '
                'visible tip (4.6-5.2 cm in front of the door in every domed fit); the rim is hidden, so it is set by GE\'s 64 mm shell: -0.017')
ap.add_argument('--lens-dome', type=float, default=0.064, help='m the shell rises above its rim (GE VLA2 12 in: 64 mm). Fit error over the user\'s 3 '
                'photos: this shell 1.369, flat front 1.601; free fits 1.29-1.35 trade the hidden rim against the height')
ap.add_argument('--lens-profile', choices=('parab', 'ellip'), default='ellip', help='dome profile: half-ellipse (steep sides, flat top: reproduces the '
                'wide flat sky reflection in the user\'s photos; the paraboloid gives a round one) or paraboloid')
ap.add_argument('--facet-pitch', type=float, default=0.00465, help='m, the lens\'s staggered pillow facets (4.65 mm from the user\'s photos, both)')
ap.add_argument('--lens-tint', default='0.10,0.035,0.035;0.10,0.07,0.025;0.035,0.055,0.06', help='linear base colours of the unlit red;amber;green lens (tinted polycarbonate)')
ap.add_argument('--segments', type=int, default=96, help='segments round a full circle')
ap.add_argument('--no-mount', action='store_true', help='leave out the twin\'s top mount')
ap.add_argument('--backplate', action='store_true', help='add a backplate (heads 22 and 25; the twin\'s type s002)')
ap.add_argument('--backplate-size', default='0.617,1.328', help='m wide, high (twin s002: 24.3 x 52.3 in, a 5 in border round the head)')
ap.add_argument('--backplate-x', type=float, default=-0.006, help='m from the door face to the plate\'s front (twin s002: 6-14 mm behind)')
ap.add_argument('--backplate-border', type=float, default=0.0254, help='m, the yellow border on its black front (MDOT detail SIG-304-A: one inch)')
ap.add_argument('--preview', action='store_true', help='render check views (Cycles, CPU)')
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

LAMPS = ('red', 'amber', 'green')                                   # top to bottom
EMIT = {'red': (1.0, 0.03, 0.02), 'amber': (1.0, 0.35, 0.0), 'green': (0.0, 1.0, 0.55)}   # placeholders; calibrate per photo


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


def material(name, rgba, rough=0.6, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = rgba; b.inputs['Roughness'].default_value = rough
    if emit is not None:
        b.inputs['Emission Color'].default_value = emit + (1.0,); b.inputs['Emission Strength'].default_value = 0.0
    return m


def mesh_object(name, V, F, mats, fmat=None, smooth=None):
    """smooth: None, True (all faces) or a per-face list: curved surfaces shade smooth (flat shading made the lens's sky
    reflection a polygon), cut edges and rims stay flat."""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F]); me.update()
    if smooth is not None:
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        for p, sm in zip(me.polygons, [smooth] * len(me.polygons) if isinstance(smooth, bool) else smooth):
            p.use_smooth = bool(sm)
    for m in mats:
        me.materials.append(m)
    if fmat is not None:
        for p, k in zip(me.polygons, fmat):
            p.material_index = k
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


# ---- the twin's housing and mount, in the head frame -------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.usd_import(filepath=A.twin_usd)
ob = {o.name: o for o in bpy.data.objects}
lens_w = {k: np.array([ob[f'{k.capitalize()}Light'].matrix_world @ p.co for p in ob[f'{k.capitalize()}Light'].data.vertices])
          for k in LAMPS}
zc = {k: 0.5 * (v[:, 2].max() + v[:, 2].min()) for k, v in lens_w.items()}
yc = {k: 0.5 * (v[:, 1].max() + v[:, 1].min()) for k, v in lens_w.items()}
DOOR = 0.099                                                         # the twin's door face round the lens openings (x)
O = np.array([DOOR, yc['amber'], zc['amber']])
LC = {k: np.array([0.0, yc[k] - O[1], zc[k] - O[2]]) for k in LAMPS}    # lens centres on the door face, head frame


def baked(o):
    """World-space copy of a twin mesh, moved into the head frame."""
    V = np.array([o.matrix_world @ p.co for p in o.data.vertices]) - O
    return V, [list(p.vertices) for p in o.data.polygons], [p.material_index for p in o.data.polygons]


Vh, Fh, _ = baked(ob['Housing'])
rmin = np.min([np.hypot(Vh[:, 1] - c[1], Vh[:, 2] - c[2]) for c in LC.values()], 0)
ring = (np.abs(Vh[:, 0]) < 0.004) & (np.abs(rmin - 0.155) < 0.005)       # the twin visors' back rims on the door
keep = [f for f in Fh if not (Vh[f, 0].max() > 0.01 or ring[f].all())]  # nothing but the visors stands 1 cm out of the door
used = sorted({i for f in keep for i in f}); remap = {j: i for i, j in enumerate(used)}
Vh = Vh[used]; Fh = [[remap[i] for i in f] for f in keep]
Vm, Fm, _ = baked(ob['HousingClip'])
TWIN_DEPTH = -Vh[:, 0].min()                                         # 0.201: the twin housing's depth behind the door
for V_ in (Vh, Vm):
    V_[:, 0] = np.where(V_[:, 0] < 0, V_[:, 0] * A.housing_depth / TWIN_DEPTH, V_[:, 0])
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights):  # the twin's lenses, lights and MDL materials go
    for m in list(coll):
        coll.remove(m)

# The twin's door faces are solid rectangles (two triangles per section at x ~ +0.003) with its lens discs stuck on in
# front; Econolite's lenses sit behind the door face, so each rectangle is replaced by a plate with a round hole of the
# visor's outer radius (found 2026-12-10: the solid face hid every set-back lens in renders).
ro_hole = A.visor_inner_radius + A.visor_wall
Cf = Vh[np.array(Fh)].mean(1) if all(len(f) == 3 for f in Fh) else np.array([Vh[f].mean(0) for f in Fh])
front = {}
for k, c in LC.items():
    sel = [i for i, f in enumerate(Fh) if Cf[i, 0] > -0.01 and np.hypot(Cf[i, 1] - c[1], Cf[i, 2] - c[2]) < 0.15]
    front[k] = sel
drop_ids = {i for s in front.values() for i in s}
plates = {k: (Vh[np.unique(np.concatenate([Fh[i] for i in s]))]) for k, s in front.items()}
Fh = [f for i, f in enumerate(Fh) if i not in drop_ids]
print(f'[econolite_head] removed the twin\'s solid door faces: {[len(s) for s in front.values()]} triangles per section')
YELLOW = srgb('CE990A')                                              # the twin's housing texture, mean colour
M = {'yellow': material('housing_yellow', YELLOW, 0.55), 'black': material('visor_inside_flat_black', (0.012, 0.012, 0.012, 1), 0.9),
     'lens': material('lens_unlit', (0.03, 0.03, 0.03, 1), 0.25)}
def lens_material(name, tint, emit):
    """The LED module's front shell: a smooth glossy polycarbonate coat (it mirrors the sky and the black visor) over a
    tinted, staggered pillow-faceted base; its light follows the facets. Lamp colour and strength sit in the nodes
    'lamp_colour' (RGB) and 'lamp_strength' (Value, 0 = off), which blender_reference.py sets."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, Lk = nt.nodes, nt.links
    b = N['Principled BSDF']; b.inputs['Roughness'].default_value = 0.35
    b.inputs['Coat Weight'].default_value = 1.0; b.inputs['Coat Roughness'].default_value = 0.03; b.inputs['Coat IOR'].default_value = 1.58
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Object'], sep.inputs[0])
    def op(kind, a, b_=None, v=None):
        n_ = N.new('ShaderNodeMath'); n_.operation = kind
        for i, x in enumerate((a, b_)):
            if x is None: continue
            if isinstance(x, (int, float)): n_.inputs[i].default_value = x
            else: Lk.new(x, n_.inputs[i])
        return n_.outputs[0]
    p = A.facet_pitch
    v = op('DIVIDE', sep.outputs['Z'], p); row = op('FLOOR', v)
    u = op('ADD', op('DIVIDE', sep.outputs['Y'], p), op('MULTIPLY', op('MODULO', row, 2.0), 0.5))      # every other row offset half a cell
    pill = op('MULTIPLY', op('SINE', op('MULTIPLY', op('FRACT', u), math.pi)), op('SINE', op('MULTIPLY', op('FRACT', v), math.pi)))
    tn = N.new('ShaderNodeRGB'); tn.name = tn.label = 'lens_tint'; tn.outputs[0].default_value = tint + (1.0,)
    sc_ = N.new('ShaderNodeVectorMath'); sc_.operation = 'SCALE'; Lk.new(tn.outputs[0], sc_.inputs[0])
    Lk.new(op('ADD', 0.7, op('MULTIPLY', op('SUBTRACT', 1.0, pill), 1.5)), sc_.inputs['Scale']); Lk.new(sc_.outputs[0], b.inputs['Base Color'])   # light facet edges
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.8; bump.inputs['Distance'].default_value = 0.0008
    Lk.new(pill, bump.inputs['Height']); Lk.new(bump.outputs['Normal'], b.inputs['Normal'])          # facets under the smooth coat
    col = N.new('ShaderNodeRGB'); col.name = col.label = 'lamp_colour'; col.outputs[0].default_value = emit + (1.0,)
    st = N.new('ShaderNodeValue'); st.name = st.label = 'lamp_strength'; st.outputs[0].default_value = 0.0
    Lk.new(col.outputs[0], b.inputs['Emission Color'])
    Lk.new(op('MULTIPLY', st.outputs[0], op('ADD', 0.75, op('MULTIPLY', pill, 0.5))), b.inputs['Emission Strength'])   # brighter facet centres
    return m
TINT = [tuple(float(x) for x in t.split(',')) for t in A.lens_tint.split(';')]
for k, tint in zip(LAMPS, TINT):
    M[k] = lens_material(f'lit_{k}', tint, EMIT[k])
parts = {'housing': (Vh, Fh)}
mesh_object('housing', Vh, Fh, [M['yellow']])
if not A.no_mount:
    parts['mount_top'] = (Vm, Fm); mesh_object('mount_top', Vm, Fm, [M['yellow']])

# ---- Econolite visors and lenses ----------------------------------------------------------------------------------
ri, ro, t = A.visor_inner_radius, A.visor_inner_radius + A.visor_wall, math.radians(A.visor_tilt)
Lx, drop = A.visor_length * math.cos(t), A.visor_length * math.sin(t)
half = A.slot_angle / 2
n = max(8, math.ceil(A.segments * (360 - A.slot_angle) / 360))
phis = np.radians(np.linspace(-90 + half, 270 - half, n + 1))        # round the axis, 0 = +y (right), 90 = up
for k in LAMPS:
    c = LC[k]
    def pt(r, p, x):                                                 # generator lines run along the tilted visor axis
        return (x, c[1] + r * math.cos(p), c[2] + r * math.sin(p) - (x / Lx * drop if Lx else 0.0))
    V, F, fm = [], [], []
    for p in phis:
        V += [pt(ro, p, 0.0), pt(ro, p, Lx), pt(ri, p, 0.0), pt(ri, p, Lx)]   # outer door, outer mouth, inner door, inner mouth
    for j in range(n):
        a, b = 4 * j, 4 * (j + 1)
        F += [[a, b, b + 1, a + 1], [a + 2, a + 3, b + 3, b + 2], [a + 1, b + 1, b + 3, a + 3], [a, a + 2, b + 2, b]]
        fm += [0, 1, 0, 0]                                           # outer wall, inner wall (black), mouth rim, back rim
    e = 4 * n
    F += [[0, 1, 3, 2], [e, e + 2, e + 3, e + 1]]; fm += [0, 0]      # the slot's two cut edges
    parts[f'visor_{k}'] = (np.array(V), F); mesh_object(f'visor_{k}', V, F, [M['yellow'], M['black']], fm, smooth=[j % 4 < 2 for j in range(4 * n)] + [False, False])
    # door plate: the section's front rectangle (from the removed twin face) with a round hole the visor sits on
    pv = plates[k]; y0, y1, z0, z1 = pv[:, 1].min(), pv[:, 1].max(), pv[:, 2].min(), pv[:, 2].max()
    corners = [math.atan2(zz - c[2], yy - c[1]) for yy, zz in ((y1, z1), (y0, z1), (y0, z0), (y1, z0))]
    ang = np.sort(np.concatenate([np.radians(np.linspace(0, 360, A.segments, endpoint=False)), np.mod(corners, 2 * np.pi)]))
    Vp, Fp = [], []
    for a_ in ang:
        dy, dz = math.cos(a_), math.sin(a_)
        s_box = min((y1 - c[1]) / dy if dy > 1e-9 else (y0 - c[1]) / dy if dy < -1e-9 else 9,
                    (z1 - c[2]) / dz if dz > 1e-9 else (z0 - c[2]) / dz if dz < -1e-9 else 9)   # ray to the rectangle's edge
        Vp += [(0.0, c[1] + ro_hole * dy, c[2] + ro_hole * dz), (0.0, c[1] + s_box * dy, c[2] + s_box * dz)]
    m_ = len(ang)
    Fp = [[2 * i, 2 * ((i + 1) % m_), 2 * ((i + 1) % m_) + 1, 2 * i + 1] for i in range(m_)]
    parts[f'door_{k}'] = (np.array(Vp), Fp); mesh_object(f'door_{k}', Vp, Fp, [M['yellow']])
    # lens: the LED module's polycarbonate front shell sticks out of the door opening (GE VLA2 12 in: shell 64 mm ahead of
    # its flange, lit lens 275 mm across): a straight skirt from the door face to --lens-skirt, capped by a paraboloid dome
    # --lens-dome high; both are the lit part ('lit_<k>'). Between the shell and the door opening, a dark ring ('lens_<k>').
    full = np.radians(np.linspace(0, 360, A.segments, endpoint=False)); rl = A.lens_diameter / 2; nf = len(full)
    rings = np.sin(np.linspace(0.0, math.pi / 2, 17)[1:])                                     # dome rings, rho / rl, dense at the rim
    Vl = [(A.lens_skirt + A.lens_dome, c[1], c[2])]
    for q in rings:
        hq = (1 - q * q) if A.lens_profile == 'parab' else math.sqrt(max(0.0, 1 - q * q))
        Vl += [(A.lens_skirt + A.lens_dome * hq, c[1] + rl * q * math.cos(p), c[2] + rl * q * math.sin(p)) for p in full]
    Fl = [[0, 1 + i, 1 + (i + 1) % nf] for i in range(nf)]
    for j in range(len(rings) - 1):
        a0, b0 = 1 + j * nf, 1 + (j + 1) * nf
        Fl += [[a0 + i, b0 + i, b0 + (i + 1) % nf, a0 + (i + 1) % nf] for i in range(nf)]
    e0 = len(Vl) - nf; Vl += [(-0.001, c[1] + rl * math.cos(p), c[2] + rl * math.sin(p)) for p in full]   # skirt back to the door
    Fl += [[e0 + i, e0 + nf + i, e0 + nf + (i + 1) % nf, e0 + (i + 1) % nf] for i in range(nf)]
    parts[f'lit_{k}'] = (np.array(Vl), Fl); mesh_object(f'lit_{k}', Vl, Fl, [M[k]], smooth=True)
    Vd = [(-0.001, c[1] + r_ * math.cos(p), c[2] + r_ * math.sin(p)) for p in full for r_ in (rl, ri)]
    Fd = [[2 * i, 2 * ((i + 1) % nf), 2 * ((i + 1) % nf) + 1, 2 * i + 1] for i in range(nf)]
    parts[f'lens_{k}'] = (np.array(Vd), Fd); mesh_object(f'lens_{k}', Vd, Fd, [M['black']])

if A.backplate:                                                     # black front with a yellow border, yellow back
    bw, bh = (float(x) for x in A.backplate_size.split(',')); x1 = A.backplate_x; x0 = x1 - 0.008; b = A.backplate_border
    y0, y1, z0, z1 = -bw / 2, bw / 2, -bh / 2, bh / 2
    ys, zs = [y0, y0 + b, y1 - b, y1], [z0, z0 + b, z1 - b, z1]
    Vb, Fb, fb = [], [], []
    for i in range(3):
        for j in range(3):                                          # front face, 3 x 3 cells: the middle one black, the ring yellow
            k = len(Vb); Vb += [(x1, ys[i], zs[j]), (x1, ys[i + 1], zs[j]), (x1, ys[i + 1], zs[j + 1]), (x1, ys[i], zs[j + 1])]
            Fb.append([k, k + 1, k + 2, k + 3]); fb.append(1 if (i, j) == (1, 1) else 0)
    k = len(Vb); Vb += [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)]; Fb.append([k, k + 1, k + 2, k + 3]); fb.append(0)   # back
    for (ya, za), (yb, zb) in (((y0, z0), (y1, z0)), ((y1, z0), (y1, z1)), ((y1, z1), (y0, z1)), ((y0, z1), (y0, z0))):    # edges
        k = len(Vb); Vb += [(x0, ya, za), (x0, yb, zb), (x1, yb, zb), (x1, ya, za)]; Fb.append([k, k + 1, k + 2, k + 3]); fb.append(0)
    parts['backplate'] = (np.array(Vb), Fb); mesh_object('backplate', Vb, Fb, [M['yellow'], material('backplate_black', (0.02, 0.02, 0.02, 1), 0.6)], fb)

# ---- checks, then save ----------------------------------------------------------------------------------------------
vz = np.array([LC[k][2] for k in LAMPS])
mouth = np.array(parts['visor_amber'][0])[1::4]                       # outer mouth points of the middle visor
gap = np.degrees(phis[0] - phis[-1] + 2 * np.pi)
print(f'[econolite_head] lens centres z {np.round(vz, 4)} -> spacing {np.round(-np.diff(vz), 4)} m; lenses across y {np.round([LC[k][1] for k in LAMPS], 4)}')
print(f'[econolite_head] visor: inner r {ri:.4f}, wall {A.visor_wall:.4f}, length {A.visor_length:.3f} (x reach {Lx:.4f}, mouth drop {drop:.4f} = {A.visor_tilt:.1f} deg), '
      f'slot {gap:.1f} deg open (chord {2 * ri * math.sin(math.radians(gap / 2)):.3f} m); mouth x {mouth[:, 0].min():.4f}..{mouth[:, 0].max():.4f}')
print(f'[econolite_head] housing x {Vh[:, 0].min():+.3f}..{Vh[:, 0].max():+.3f}, y {Vh[:, 1].min():+.3f}..{Vh[:, 1].max():+.3f}, '
      f'z {Vh[:, 2].min():+.3f}..{Vh[:, 2].max():+.3f}; {len(Vh)} vertices, {len(Fh)} faces kept of the twin housing')
os.makedirs(os.path.dirname(A.out), exist_ok=True)
params = dict(vars(A), lens_centres={k: LC[k].tolist() for k in LAMPS}, frame='origin middle lens centre on the door face; x out of the face, y right seen from the front, z up; metres',
              twin_door_x=DOOR, twin_origin=O.tolist(), slot_open_deg=gap)
tri = {}
for name, (V, F) in parts.items():
    T = [[f[0], f[i], f[i + 1]] for f in F for i in range(1, len(f) - 1)]
    tri[f'{name}_V'] = np.asarray(V, np.float32); tri[f'{name}_F'] = np.asarray(T, np.int32)
np.savez_compressed(A.out + '.npz', parts=np.array(list(parts)), params=json.dumps(params), **tri)
bpy.ops.wm.save_as_mainfile(filepath=A.out + '.blend')
try:
    bpy.ops.export_scene.gltf(filepath=A.out + '.glb', export_format='GLB')
except Exception as ex:                                                # the glb is only for viewing
    print('[econolite_head] glb export skipped:', ex)
print('[econolite_head] wrote', A.out + '.{blend,npz,glb}', 'parts', list(parts))

if A.preview:
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 32
    sc.render.resolution_x = sc.render.resolution_y = 640
    w = bpy.data.worlds.new('sky'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.65, 0.85, 1)
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(40), 0, math.radians(60)); sc.collection.objects.link(sun)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 50
    from mathutils import Vector
    views = {'front': (1, 0, 0), 'side_right': (0, 1, 0), 'below_front_like_photo': (0.42, -0.12, -0.9),
             'road_camera_45deg_22deg_below': (0.66, 0.66, -0.38), 'road_camera_10deg_22deg_below': (0.91, 0.16, -0.38)}
    target = Vector((0.12, 0.0, 0.0)); os.makedirs(A.out + '_preview', exist_ok=True)
    for vn, d in views.items():
        d = Vector(d).normalized(); cam.location = target + d * 3.2
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = f'{A.out}_preview/{vn}.png'; bpy.ops.render.render(write_still=True)
    print('[econolite_head] previews in', A.out + '_preview/')
