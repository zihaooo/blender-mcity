"""Check a saved scene. Every check runs and reports all it finds; nothing is rendered.

blender -b SCENE --python scripts/check/verify.py -- [--output findings.json]

Findings that are known and accepted stand in layout/known_findings.json with their reason. The script ends with an error
when it finds anything else, or when an accepted finding no longer occurs.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(Path(__file__).resolve().parent)]
from components.road.lifts import PAINT
from components.road.marking.swing import growth
from mcity.blender.common import whole
from mcity.classes import CLASSES, UNCONFIRMED, family, group, having

KNOWN = ROOT/'layout/known_findings.json'
# Shells and castings that must be closed, and things that stand free of their neighbours.
CLOSED = ('both_sign', 'chevron_sign', 'construction', 'cone', 'pail', 'drum', 'impact_barrel', 'impact_cushion', 'guardrail', 'bin')
FREE = CLOSED[:-1]+('bare_post',)
STANDING = 'cone', 'looper_cone', 'drum', 'impact_barrel'   # stand loose on whatever is below them
SHEETS = 'crack', 'joint', 'stain'                         # thin sheets on the paving
PICTURES = 25                                              # MB of road pictures in one scene; more should be linked from a library
LAMPS = 'lit_red', 'lit_amber', 'lit_green', 'led_off'     # the lamps make their colour themselves
# Every part of this name is the same product: size of its face in metres.
SHARED = {'stop_red': (.7239, .7239)}
SWING = 2.                                                 # largest growth of a reading error along the curve of a painted line
CHECKS = []


def check(function):
    CHECKS.append(function)
    return function


def is_a(name, kinds):
    return family(name) in kinds or any(family(name).startswith(k+'_') for k in kinds)


def path_of(collection, parents):
    names = []
    while collection is not None and collection is not bpy.context.scene.collection:
        names.append(collection.name.split('.')[0])
        collection = parents.get(collection)
    return '/'.join(reversed(names))


class Scene:
    """The objects of the scene, with the lookups that the checks share."""
    def __init__(self):
        self.scene = bpy.context.scene
        self.meshes = [o for o in self.scene.objects if o.type == 'MESH']
        self.roots = [o for o in self.scene.objects if o.type == 'EMPTY' and 'class' in o]
        parents = {c: p for p in [self.scene.collection, *self.scene.collection.children_recursive] for c in p.children}
        self.groups = defaultdict(list)
        for c in self.scene.collection.children_recursive:
            for o in c.objects:
                self.groups[o].append(path_of(c, parents))

    def parts(self, name):
        return [o for o in self.meshes if o.parent and o.name.split('.')[0] == f'{o.parent.name}_{name}']


@check
def settings(s):
    """Cycles on the GPU, the site camera, and the sky packed into the file."""
    if s.scene.render.engine != 'CYCLES' or s.scene.cycles.device != 'GPU':
        yield 'scene', 'does not render with Cycles on the GPU'
    if s.scene.camera is None or s.scene.camera.name != 'site_overview':
        yield 'scene', 'has not site_overview as its camera'
    if s.scene.world is None or s.scene.world.name != 'mcity sky P05' or not any(i.packed_file for i in bpy.data.images if 'P05' in i.name):
        yield 'scene', 'has not the packed sky P05'


@check
def meshes(s):
    """Every mesh has a parent, one collection, UVs and valid faces with an area."""
    seen = set()
    for o in s.meshes:
        if o.parent is None or o.parent.type != 'EMPTY':
            yield o.name, 'has no parent object'
        if len(s.groups[o]) != 1:
            yield o.name, f'lies in {len(s.groups[o])} collections'
        m = o.data
        if m in seen:
            continue
        seen.add(m)
        if not m.polygons:
            if not o.modifiers:
                yield o.name, 'is empty'
            continue
        if not m.uv_layers.active:
            yield o.name, 'has no UV map'
        if m.library is None and m.validate():
            yield o.name, 'had invalid faces'
        area = np.empty(len(m.polygons), 'f')
        m.polygons.foreach_get('area', area)
        if not (area > 0).all():
            yield o.name, f'has {(area <= 0).sum()} faces without area'


@check
def objects(s):
    """Every object has a known type, lies in the collection of its type, and names the code that made it, which lies in the folder of the same name."""
    for o in s.roots:
        kind = o['class']
        if kind not in CLASSES:
            yield o.name, f'has the unknown type {kind}'
        elif s.groups[o] != [group(kind, o.name)]:
            yield o.name, f'lies in {s.groups[o]}, its type belongs to {group(kind, o.name)}'
        if not o.children:
            yield o.name, 'has no parts'
        if not (ROOT/str(o.get('source'))).is_file():
            yield o.name, f"names a source that does not exist: {o.get('source')}"
        elif kind in CLASSES:
            deep = 1 if group(kind, o.name) == 'misc' else 2                # components/<group>/<family>/... or components/<group>/<family>.py
            made = '/'.join(Path(o['source']).with_suffix('').parts[1:1+deep])
            if made not in ('/'.join(group(kind, o.name).split('/')[:deep]), CLASSES[kind].get('code')):
                yield o.name, f"is made by {o['source']}, outside the folder of its collection {group(kind, o.name)}"
    for o in s.meshes:
        if set(s.groups[o]) & UNCONFIRMED and o.get('type_confirmed') is not False:
            yield o.name, 'is of a type nobody confirmed, but is not marked so'


@check
def numbers(s):
    """The numbered objects are those of layout/objects.csv, at the same places."""
    from register import differences, objects as found
    from mcity import ids
    new, missing, moved = differences(found(s.scene), ids.rows())
    yield from ((n, 'is not in layout/objects.csv') for n in new)
    yield from ((n, 'is in layout/objects.csv but not in the scene') for n in missing)
    yield from ((n, f'stands {d:.3f} m from its place in layout/objects.csv') for n, d in moved.items())


@check
def paint(s):
    """Markings lie on triangles of their road, as far above it as components/road/lifts.py says."""
    for o in s.meshes:
        if s.groups[o] != ['road/marking']:
            continue
        road = bpy.data.objects.get(o.parent.name+'_surface')
        if road is None or road.matrix_world != o.matrix_world:
            yield o.name, 'has no road surface of the same frame'
            continue
        tree = KDTree(len(road.data.vertices))
        for v in road.data.vertices:
            tree.insert(v.co, v.index)
        tree.balance()
        hits = [tree.find(v.co-Vector((0, 0, PAINT))) for v in o.data.vertices]
        if max(h[2] for h in hits) > 1e-5:
            yield o.name, f'is up to {max(h[2] for h in hits):.4f} m off the road'
            continue
        turned = lambda t: t[t.index(min(t)):]+t[:t.index(min(t))]   # cutting a hole can change the first corner, not the direction
        triangles = {turned(tuple(p.vertices)) for p in road.data.polygons}
        if any(turned(tuple(hits[i][1] for i in p.vertices)) not in triangles for p in o.data.polygons):
            yield o.name, 'does not follow the triangles of the road'


@check
def lines(s):
    """The points of each painted line stand so evenly that its curve cannot swing out between them."""
    rows = json.loads((ROOT/'layout/markings.json').read_text())
    for colour in ('white', 'yellow', 'blue'):
        for n, (_, points, *_) in enumerate(rows[colour]):
            if growth(points) > SWING:
                yield f'{colour}/{n}', f'moves by {growth(points):.1f} cm when one point is read 1 cm wrong: spread its points evenly in layout/markings.json'


@check
def signals(s):
    """73 heads, each fitted on two photos or more, and all lamps off."""
    heads = {o.name: o for o in s.roots if o['class'] == 'head'}
    for name in {f'head_{i:03}' for i in range(73)} ^ set(heads):
        yield name, 'is missing or not one of the 73 heads'
    for name, o in heads.items():
        if o.get('fit_views', 0) < 2:
            yield name, 'was fitted on fewer than two photos'
    lamps = [m for m in bpy.data.materials if m.node_tree and m.node_tree.nodes.get('lamp_strength')]
    if len(lamps) < 3:
        yield 'lamps', 'are not the three lamp materials'
    for m in lamps:
        if m.node_tree.nodes['lamp_strength'].outputs[0].default_value:
            yield m.name, 'is switched on'


@check
def shared(s):
    """Equal products have the same mesh, up to rounding."""
    corners = lambda o: np.array([v.co for v in o.data.vertices])
    for part, size in SHARED.items():
        users = s.parts(part)
        if not users:
            yield part, 'does not occur'
            continue
        common = corners(max(users, key=lambda o: o.data.users))
        for o in users:
            own = corners(o)
            if own.shape != common.shape or abs(own-common).max() > 1e-5:
                yield o.name, 'has another shape than the others'
            if max(abs(a-b) for a, b in zip(sorted(o.dimensions)[1:], size)) > 1e-4:
                yield o.name, f'measures {tuple(round(d, 4) for d in o.dimensions)} m'


@check
def closed(s):
    """Shells and castings are closed: every edge has two faces."""
    seen = set()
    for o in s.meshes:
        if o.data in seen or not is_a(o.parent.name, CLOSED):
            continue
        seen.add(o.data)
        edge = np.empty(len(o.data.loops), 'i')
        o.data.loops.foreach_get('edge_index', edge)
        open_ = (np.bincount(edge, minlength=len(o.data.edges)) != 2).sum()
        if open_:
            yield o.name, f'has {open_} open edges'


@check
def clearance(s):
    """Channelizers, barrels, guardrails and work signs cut into no other object."""
    ground = having('ground') | having('lawn_passes')

    @lru_cache(None)
    def tree(o):
        return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
    solid = [o for o in s.meshes if o.parent and o.data.polygons and family(o.parent.name) not in ground]
    box = np.array([[f(c) for f in (min, max) for c in zip(*(o.matrix_world @ Vector(v) for v in o.bound_box))] for o in solid])
    found = set()
    for i, o in enumerate(solid):
        if not is_a(o.parent.name, FREE):
            continue
        near = np.flatnonzero((box[:, :3] <= box[i, 3:]).all(1) & (box[:, 3:] >= box[i, :3]).all(1))
        for j in near:
            other = solid[j]
            pair = tuple(sorted((o.parent.name, other.parent.name)))
            # A cone, drum or barrel stands on a flush cover, no deeper than the cover is thick.
            thick = CLASSES[family(other.parent.name)].get('flush')
            if thick and is_a(o.parent.name, STANDING) and box[i, 2] >= box[j, 5]-thick:
                continue
            if pair[0] != pair[1] and pair not in found and tree(o).overlap(tree(other)):
                found.add(pair)
                yield pair[0], f'cuts into {pair[1]} ({o.name}, {other.name})'


@check
def road_sheets(s):
    """Cracks, joints and stains lie a few millimetres above the paving, and the passes that measure the paving leave them out.
    A heap has a height of its own, from layout/pavement_dirt.json: it may rise so far above the paving, and its lumps a tenth more."""
    sheets = [o for o in s.meshes if o.parent and family(o.parent.name) in SHEETS]
    if not sheets:
        return
    covers = {name for name, c in CLASSES.items() if c['group'] == 'road/cover'}       # a crack may end on the frame of a cover
    paving = [o for o in s.meshes if o.parent and (family(o.parent.name) in having('ground') and o.name.endswith('_surface') or family(o.parent.name) in covers)]
    points, faces = [], []
    for o in paving:
        faces += [[i+len(points) for i in p.vertices] for p in o.data.polygons]
        points += [o.matrix_world @ v.co for v in o.data.vertices]
    below = BVHTree.FromPolygons(points, faces)
    for o in sheets:
        if not o.get('hide_in_measurement_passes'):
            yield o.name, 'is not marked hide_in_measurement_passes'
        middle, reach = [o.matrix_world @ p.center for p in o.data.polygons], .05+1.1*o.get('height', 0)
        found = [below.ray_cast(m, Vector((0, 0, -1)), reach)[3] for m in middle[::max(1, len(middle)//500)]]
        off = sum(d is None or d < .001 for d in found)
        if off:
            yield o.name, f'does not lie on the paving at {off} of {len(found)} places'


@check
def colours(s):
    """Materials have one shader, and where nodes make the colour, its linear average is stored for the colour score."""
    for m in {slot.material for o in s.meshes for slot in o.material_slots if slot.material}:
        if m.library or m.name in LAMPS:
            continue
        shaders = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
        if len(shaders) != 1:
            yield m.name, f'has {len(shaders)} shaders'
        elif shaders[0].inputs['Base Color'].is_linked and 'average_base_colour' not in m:
            yield m.name, 'has no average_base_colour, so the colour score would leave it out'
    pictures = [i for i in bpy.data.images if i.name.startswith('road_')]
    for i in pictures:
        if not i.packed_file:
            yield i.name, 'is not packed into the scene'
    size = sum(i.packed_file.size for i in pictures if i.packed_file)/1e6
    if size > PICTURES:
        yield 'scene', f'holds {size:.0f} MB of road pictures, more than {PICTURES}'


@check
def libraries(s):
    """The plants come from the versions that library/versions.json lists for this scene, and every material name exists once."""
    files = [Path(bpy.path.abspath(l.filepath)) for l in bpy.data.libraries]
    if shared := next((f for f in files if f.parent.name == 'material'), None):
        row = json.loads((shared.parent.parent/'versions.json').read_text())['scenes'][s.scene['library']]
        numbered = {f.stem for f in files if f != shared}
        for name in sorted(numbered ^ {f'{k}_v{v}' for k, v in row.items() if k != 'plant_material'}):
            yield name, 'is linked, but not listed for this scene' if name in numbered else 'is listed for this scene, but not linked'
    names = [m.name for m in bpy.data.materials]
    for name in sorted({n for n in names if names.count(n) > 1}):
        yield name, f'exists {names.count(name)} times, so a script that looks it up by name finds only one of them'


@check
def limbs(s):
    """Every file of traced limbs belongs to a tree of the scene."""
    names = {o.name for o in s.roots}
    for file in sorted((ROOT/'layout/placements/limbs').glob('*.json')):
        if file.stem not in names:
            yield file.stem, 'has traced limbs but is not in the scene'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--output', type=Path, help='write all findings as JSON')
    ap.add_argument('--known', type=Path, default=KNOWN)
    ap.add_argument('--show', type=int, default=15, help='findings printed for each check')
    opts = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    known = {(k['check'], k['object']) for k in json.loads(opts.known.read_text())['findings']} if opts.known.exists() else set()
    whole()
    s, everything, bad = Scene(), [], 0
    for function in CHECKS:
        try:
            found = sorted(set(function(s)))
        except Exception as error:      # a broken check must not hide the others
            found = [('check', f'stopped: {error!r}')]
        everything += [dict(check=function.__name__, object=o, finding=f) for o, f in found]
        fresh = [(o, f) for o, f in found if (function.__name__, o) not in known]
        bad += len(fresh)
        print(f'{"PASS" if not fresh else "FAIL"} {function.__name__}: {function.__doc__} {len(found)-len(fresh)} known, {len(fresh)} new', flush=True)
        for o, f in fresh[:opts.show]:
            print(f'     {o} {f}')
        if len(fresh) > opts.show:
            print(f'     and {len(fresh)-opts.show} more')
    gone = known-{(e['check'], e['object']) for e in everything}
    for name, o in sorted(gone):
        print(f'GONE {name}: {o} no longer occurs, take it out of {opts.known.name}')
    if opts.output:
        opts.output.write_text(json.dumps(everything, indent=1)+'\n')
    print(f'{len(s.roots)} objects, {len(s.meshes)} meshes, {bad} new findings, {len(gone)} outdated', flush=True)
    sys.exit(bool(bad or gone))


main()
