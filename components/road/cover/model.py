"""Roads / cover. Covers, hand holes, grates and inlets, from layout/placements/covers.json. Dimensions in metres.

shapes.py has laid them on the ground mesh (work/covers.json). Here each piece is built from its kind (round.py, square.py, grate.py,
inlet.py, small.py), tilted with the surface that carries it, and the surface is cut out below it (opening.py). Pieces of the same
kind and size share their meshes. The number of an object is its number in the list."""
import json
from collections import Counter

from mathutils import Matrix, Vector

from components.road.cover import buried, grate, inlet, iron, small, square
from components.road.cover import round as cast
from components.road.cover.lines import around, chipped, covered, wider
from components.road.cover.opening import cut, surfaces
from mcity.blender.parts import ROOT, Instance, np, pi

INLETS = 'vaned', 'box', 'flat'                  # kinds that lie in the gutter
STAY = 'curb', 'curb_drop', 'curb_path'          # surfaces that an inlet leaves whole: the curb line goes on below it
FLUSH = .003                                    # least height of a rim above its surface


def piece(o, r):
    """Builds the parts of one piece. Returns its size without the concrete: radius or (length, width)."""
    kind, radius = r['kind'], r['length']/2
    if kind in cast.RADIUS:
        getattr(cast, kind)(o, *r.get('words', []))
        return cast.RADIUS[kind]
    if kind in ('waffle', 'holed'):
        getattr(cast, kind)(o, radius)
    elif kind in ('dome', 'slots', 'ringslots'):
        getattr(grate, kind)(o, radius)
    elif kind in ('valve', 'marker'):
        getattr(small, kind)(o, radius)
    elif kind == 'cleanout':
        small.cleanout(o, radius, r['cap'])
    elif kind == 'lid':
        square.lid(o, r['length'], r['width'])
    elif kind == 'polymer':
        square.polymer(o, r['length'], r['width'], r['rise'], r.get('body', 'concrete'))
    elif kind in INLETS:
        getattr(inlet, kind)(o, r, inlet.Ground(r))
        grate.pit(o, inlet.hole(r, .01), -.012, .5)
    else:
        raise ValueError(f"cover {r['number']}: no model for the kind {kind}")
    return (r['length'], r['width']) if kind in ('lid', 'polymer', *INLETS) else radius


def surround(o, r, size, rise, skins):
    """The concrete round a casting, and the edge of the ground where that stands higher than the iron. Returns the outline of the
    hole in the ground, in the frame of the piece, or None where the piece simply lies on top."""
    outer, turn, line = size, 0., around(size)
    if r.get('ring'):
        outer = wider(size, r['ring'])
        if 'ring_turn' in r:                     # a square field round a round cover, cut into the asphalt
            outer, turn = (2*outer, 2*outer), (r['ring_turn']-r['turn'])*pi/180
        line = around(outer, turn)
        if r['kind'] == 'lid' and 'edge' not in r:
            line = chipped(line, r['number'])
        # concrete round a sunk piece lies on the ground; round a raised one it ends a little below the iron
        slit = r.get('slit', 0)                  # open joint round the iron, with stones and dirt in it
        if slit:
            square.collar(o, size, around(wider(size, slit+.002)), -.02, mat=skins[r['on']], label='bank')
        square.collar(o, wider(size, slit), line, .004-rise if rise < 0 else -min(.008, max(.002, rise-.002)), down=.08+abs(rise), turn=turn)
    if 'edge' in r:
        top = np.array(r['edge'])-rise-.0005     # follows the ground outside, just below it: no side that stands out
        foot = np.minimum(top, .004 if rise < 0 else -.003) if r['ground'] == 'soil' else None      # soil slopes down to the iron
        line = around(r['outer'], n=len(top))
        square.collar(o, r['visible']/2 if 'visible' in r else outer, line, top, foot, .04, mat=skins[r['on']], label='bank')
    elif r['kind'] == 'marker' or r['kind'] in cast.RADIUS and rise > .02:
        return None
    return covered(line)


def covers():
    """Called by scripts/build/details.py after the surfaces are built."""
    file = ROOT/'work/covers.json'
    if not file.exists():
        raise FileNotFoundError(f'{file}: run scripts/build/road_details.py first')
    iron.dress()
    skins = {o.parent.get('feature'): o.data.materials[0].name.split('.')[0] for o in surfaces() if o.name.endswith('_surface')}
    holes, kinds = [], Counter()
    for r in json.loads(file.read_text()):
        up = Vector((-r['slope'][0], -r['slope'][1], 1)).normalized()
        turn = Vector((0, 0, 1)).rotation_difference(up).to_matrix() @ Matrix.Rotation(r['turn']*pi/180, 3, 'Z')
        if r['kind'] in INLETS:                  # drawn from the gutter up
            o = Instance(r['type'], (r['x'], r['y'], r['z']), idx=r['number'])
            piece(o, r)
            hole = inlet.hole(r)
        else:
            rise = r['rise'] if r['rise'] < 0 else max(r['rise'], FLUSH)
            o = Instance(r['type'], Vector((r['x'], r['y'], r['z']))+up*rise, idx=r['number'])
            size = piece(o, r)
            hole = surround(o, r, size, rise, skins)
            buried.cover(o, r, wider(size, 0 if 'ring_turn' in r else r.get('ring', 0)), rise, skins)
        o.finish()
        o.obj.rotation_euler = turn.to_euler()
        for key in ('kind', 'note', 'invented'):
            if r.get(key):
                o.obj[key] = r[key]
        for child in o.obj.children:             # read by the nodes of iron.py
            inside = child.name.endswith('_floor')           # the iron in an opening of an inlet: all recess, and in shade
            child['level'] = -1. if inside else child.location.z
            if child.name.endswith('_loose_stones'):
                child['hide_in_measurement_passes'] = True   # as those of the gravel: the passes measure what lies below
            child['tone_offset'] = [v*(inlet.SHADE if inside else 1)-1 for v in r['tone']]
        if hole is not None:
            points = np.array([turn @ Vector((*p, 0)) for p in hole])[:, :2]+[r['x'], r['y']]
            holes.append((points, r['z'], STAY if r['kind'] in INLETS else ()))
        kinds[r['kind']] += 1
    area = cut(holes)
    if (area == 0).any():
        raise ValueError(f'no ground below {(area == 0).sum()} openings')
    print('Covers:', dict(kinds), len(holes), 'openings')
