"""Roads / cover. Lays the castings of layout/placements/covers.json on the ground mesh and writes work/covers.json for Blender.

Runs in the project Python after scripts/build/mesh.py, as part of scripts/build/road_details.py. For every piece: the height and slope
of the surface that carries it, and for an inlet the foot of the curb, the lines of the casting and the ground below it.
outlines() gives the areas that cracks, joints, paint and stones have to leave free."""
import json

import numpy as np
import shapely as sh

from components.roads.cover.lines import around, covered, turned, wider
from components.roads.drape import ground
from mcity import ROOT

PLAN = ROOT/'layout/placements/covers.json'
FILE = ROOT/'work/covers.json'
INLETS = 'vaned', 'box', 'flat'                  # kinds that lie in the gutter
SQUARE = 'lid', 'polymer', *INLETS
RIM = 0., .015                                  # distances from the outline where the ground is read; farther out it may fall away
SEEN = .004                                     # ground that stands higher than this above the iron gets an edge
FOOT = .004                                     # the grate of an inlet ends where the curb has risen by this
BACK, HOOD = .14, .19                           # depth of the back of a vaned inlet, and of the hood of a box behind the middle of the face
OPEN = .66                                      # share of the height of the curb up to which the hood is open
DENSE = 96                                      # points round the edge of the ground: it follows the round section of a curb
GAP = .03                                       # least width of the edge of the ground round a sunk piece
KINDS = ('segment', 'pad', 'intersection', 'roundabout', 'highway', 'crossing', 'sidewalk', 'curb', 'grass', 'gravel', 'island', 'bare_earth', 'mulch')


def rows():
    """The pieces of the list with short names, the factors of the tone in place of its name, and without the measured height: a
    piece lies on the ground mesh, so that it follows a changed ground."""
    plan, out = json.loads(PLAN.read_text()), []
    for r in plan['covers']:
        r = {**r, 'tone': plan['tones'][r['tone']]}
        (r['x'], r['y']), (r['length'], r['width']), r['turn'] = r.pop('at'), r.pop('size'), r.pop('turn_deg')
        del r['z']
        out.append(r)
    return out


def heights(p):
    """Drawn height and surface name at points (n, 2). The higher one counts where two meet; NaN beside the ground."""
    corners, tree, names = ground(KINDS)
    z, name = np.full(len(p), np.nan), np.full(len(p), '', object)
    i, j = tree.query(sh.points(p), predicate='intersects')
    d = corners[j][:, 1:, :2]-corners[j][:, :1, :2]
    w = np.linalg.solve(np.swapaxes(d, 1, 2), (p[i]-corners[j][:, 0, :2])[..., None])[..., 0]
    h = corners[j][:, 0, 2]+(w*(corners[j][:, 1:, 2]-corners[j][:, :1, 2])).sum(1)
    for a, v, n in zip(i, h, names[j]):
        if not v <= z[a]:
            z[a], name[a] = v, n
    return z, name


def outline(r, more=0.):
    """Area of the piece with its concrete, in MAP metres. An inlet as inlet() has laid it, with its part on the curb."""
    a, b = (r[k]/2+r.get('ring', r.get('gap', 0))+more for k in ('length', 'width'))
    if 'front' in r:
        x, joint, face = (np.array(r['skin'][k]) for k in ('x', 'joint', 'face'))
        shape = sh.Polygon(np.r_[np.c_[x, joint-r['front']], np.c_[x, face+r.get('back', r['hinge'])][::-1]]).buffer(more, join_style='mitre')
    else:
        shape = sh.box(-a, -b, a, b) if r['kind'] in SQUARE or 'ring_turn' in r else sh.Point(0, 0).buffer(a, 16)
    return sh.affinity.translate(sh.affinity.rotate(shape, r.get('ring_turn', r['turn']), (0, 0)), r['x'], r['y'])


def outlines(more=0.):
    """All pieces as they lie, for what has to leave them free. more: distance to keep."""
    return sh.union_all([outline(r, more) for r in places()])


def group(name):
    return 'paved' if name.startswith(('segment', 'pad', 'intersection', 'roundabout', 'highway', 'crossing')) else \
        'walk' if name.startswith(('sidewalk', 'curb')) and name != 'curb_gutter' else 'paved' if name == 'curb_gutter' else 'soil'


def plane(r):
    """Height in the middle and slope to the east and north of the ground round the piece. A piece across the edge of a
    walk or a curb belongs to the surface below most of its rim. Also the name of this surface and how far the ground leaves the plane."""
    ring = [outline(r, m).exterior.segmentize(.06) for m in RIM]
    p = np.vstack([sh.get_coordinates(q)[:-1] for q in ring])
    z, name = heights(p)
    kind = np.array([group(n) if n else '' for n in name])
    most = max(('walk', 'paved', 'soil'), key=lambda k: (kind == k).sum())
    use = (kind == most) & np.isfinite(z)
    a = np.c_[np.ones(use.sum()), p[use]-[r['x'], r['y']]]
    w = np.ones(len(a))
    for _ in range(8):
        fit = np.linalg.lstsq(a*w[:, None], z[use]*w, rcond=None)[0]
        miss = z[use]-a @ fit
        w = np.minimum(1, .004/np.maximum(abs(miss), 1e-9))**.5
    if 'slope' in r and most == 'soil':          # measured: a cover can lie flatter than the lawn round it
        fit = np.r_[np.median(z[use]-a[:, 1:] @ r['slope']), r['slope']]
        miss = z[use]-a @ fit
    on = max(sorted(set(name[use])), key=lambda n: (name[use] == n).sum())
    return fit, most, on, float(np.sqrt(np.mean(miss**2))), float(abs(miss).max())


def bank(r, fit):
    """The ground round a sunk piece, and round one that lies flatter than the ground: outer size and heights of the edge above the
    plane. Where soil covers the frame, the piece lies below the lowest ground above it. Nothing where no ground stands above the iron."""
    here, size, rise = np.array([r['x'], r['y']]), (r['length'], r['width']) if r['kind'] in SQUARE else r['length']/2, r['rise']

    def over(size, place=np.array):
        p = turned(place(around(size, n=DENSE)), np.radians(r['turn']))
        return heights(here+p)[0]-fit[0]-p @ fit[1:]
    inner = wider(size, r.get('ring', 0))
    if 'visible' in r:
        inner = r['visible']/2
        rise = min(rise, *[over(q).min()-.004 for q in np.linspace(inner, size, 4)])
    outer = wider(inner, r.get('gap') or max(GAP, float(over(wider(inner, GAP)).max())-rise))       # not steeper than about 45 degrees
    edge = over(outer, covered)                  # where the ground ends: no slit between the two
    if edge.max() < rise+SEEN:
        return {}
    return dict(outer=outer, edge=edge.round(4).tolist(), rise=round(float(rise), 4))


def inlet(r):
    """How the listed inlet lies on the drawn gutter and curb, seen along the curb with the curb on the left. x runs along the curb,
    y across it, 0 at the foot of the curb. Returns (x, y) of the foot, the direction, and the lines of the casting: the grate goes from
    -front, the joint to the road, to hinge, the piece at the curb from there to back; the hood of a box opens up to lintel. Also the
    skin of the ground, as heights above the plane of the gutter on a grid, with the bends of joint and curb; and that plane."""
    here = np.array([r['x'], r['y']])
    s = np.arange(-.7, .75, .01)

    def axes(way):
        return np.array([np.cos(way), np.sin(way)]), np.array([-np.sin(way), np.cos(way)])

    def section(way, t):
        """Across the curb at t metres along it: where the gutter begins and ends, where the curb ends, and whether the curb lies ahead."""
        u, v = axes(way)
        name = heights(here+t*u+s[:, None]*v)[1]
        gutter = np.array([n == 'curb_gutter' for n in name])
        curb = np.array([n.startswith('curb') for n in name]) & ~gutter
        return s[gutter].min()-.005, s[gutter].max()+.005, s[curb].max()+.005, s[curb].mean() > s[gutter].mean()
    way = np.radians(r['turn'])
    if not section(way, 0)[3]:
        way += np.pi
    t = np.linspace(-.5, .5, 25)*r['length']
    front, foot, end, _ = np.array([section(way, u) for u in t]).T
    slope, at = np.polyfit(t, foot, 1)
    wide, end = at-front.mean(), end.mean()-at
    middle = here+at*axes(way)[1]
    u, v = axes(way+np.arctan(slope))
    grid = np.array([middle+p*u+q*v for p in (-.35, -.2, 0, .2, .35) for q in np.linspace(.03-wide, -.02, 5)])
    fit = np.linalg.lstsq(np.c_[np.ones(len(grid)), grid-middle], heights(grid)[0], rcond=None)[0]
    # The piece is tilted with the gutter: the heights stand upright on its plane, at places along this plane.
    up = np.r_[-fit[1:], 1]/np.hypot(1, np.hypot(*fit[1:]))
    turn = np.array([[0, 0, up[0]], [0, 0, up[1]], [-up[0], -up[1], 0]])
    turn = np.eye(3)+turn+turn @ turn/(1+up[2])
    y, fine, z = np.arange(-wide-.05, .34, .005), np.arange(-wide-.07, .38, .004), []
    for p in t:
        q = middle+p*u+fine[:, None]*v
        q = np.c_[q-middle, heights(q)[0]-fit[0]] @ turn @ np.array([[*v, 0], [0, 0, 1]]).T
        z.append(np.interp(y, *q.T))
    # Joint and curb are bent a little on the way: how far from straight lines, as smooth curves along x.
    def bend(line):
        return np.polyval(np.polyfit(t, line, 2), t)
    joint = bend(front-at-slope*t)
    face = bend([y[(y > -.05) & (h > h.max()/2)][0] for h in z]) if r['kind'] != 'flat' else np.zeros(len(t))
    front, face = -joint.mean(), face-face.mean()
    mean = np.mean([np.interp(y+b, y, h) for b, h in zip(face, z)], 0)
    top = mean.max()

    def rises(high):
        return float(y[(y > -.05) & (mean > high)][0])
    out = dict(front=front, hinge=rises(FOOT))
    if r['kind'] == 'vaned':
        out['hinge'] = r['width']-front
        out['back'] = out['hinge']+BACK
    elif r['kind'] == 'box':
        out.update(lintel=rises(OPEN*top), back=min(end-.005, rises(.5*top)+HOOD))
    skin = dict(x=t, y=y, z=np.array(z), joint=joint+front, face=face)
    return dict(x=middle[0], y=middle[1], turn=np.degrees(np.arctan2(u[1], u[0])), **out, skin={k: v.round(4).tolist() for k, v in skin.items()},
                moved=round(float(np.hypot(*(middle+(out['hinge']-front)/2*v-here))), 3)), fit


def places():
    out = []
    for r in rows():
        r = dict(r)
        if r['kind'] in INLETS:
            new, fit = inlet(r)
            r.update(new)
        else:
            fit, r['ground'], r['on'], r['rms'], r['worst'] = plane(r)
            if 'ring_turn' not in r:
                r.update(bank(r, fit))
        r['z'], r['slope'] = float(fit[0]), [float(fit[1]), float(fit[2])]
        out.append({k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()})
    return out


def write():
    out = places()
    FILE.write_text(json.dumps(out, indent=1))
    print('cover', len(out), 'pieces')

