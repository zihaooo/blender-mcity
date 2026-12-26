"""Backgrounds / tree line. The woodland beyond the fence, landmarks from layout/placements/vegetation.json, the rest from layout/fitted/woodland.json. Dimensions in metres."""
from mcity.blender.parts import Instance, np
from mcity import ROOT
from mcity.plan import PATHS, read
from components.vegetation.tree.kinds import seen_near

SITE = ROOT/'work/site.npz'
BLEND = 12.      # metres in which the strip of grass goes from the border of the terrain mesh to the feet of the plants
ROWS = 4         # rows of faces within these metres
STEP = 25.       # length of the faces beyond them


def woodland(plan):
    from components.vegetation.tree.model import plant
    rows, paths = plan['landmarks']+plan['outside'], np.array(read(PATHS)['places'])
    for row in rows:
        plant('tree_line', seen_near(row, paths))
    verge(np.array([r[2:4] for r in rows]))


def border():
    """Points of the terrain mesh along its border, once around, and the direction outwards. At a corner the direction turns in steps."""
    with np.load(SITE) as data:
        xyz = data['xyz']
    low, high = xyz[:, :2].min(0), xyz[:, :2].max(0)
    points, out = [], []
    corner = [(1, 0), (1, .25), (1, .5), (1, .75), (1, 1), (.75, 1), (.5, 1), (.25, 1), (0, 1)]        # from one side to the next
    for axis, end, turn in ((1, low, 1), (0, high, 1), (1, high, -1), (0, low, -1)):                  # south, east, north, west
        side = xyz[np.abs(xyz[:, axis]-end[axis]) < 1e-6]
        side = side[np.argsort(turn*side[:, 1-axis])]
        this, following = np.zeros(2), np.zeros(2)
        this[axis], following[1-axis] = -1 if end is low else 1, turn
        points += [*side, *[side[-1]]*(len(corner)-2)]
        out += [this]*len(side)+[a*this+b*following for a, b in corner[1:-1]]
    return np.array(points), np.array(out), low, high


def verge(plants):
    """Grass around the terrain mesh, under all plants that stand outside it.

    It starts at the points of the mesh and reaches the height of the feet before the first plant."""
    from components.vegetation.tree.model import ground
    edge, out, low, high = border()
    near = np.clip(plants, low, high)
    away = np.abs(plants-near).max(1)
    near, away = near[away > 0], away[away > 0]
    if not len(away):
        return
    reach = np.where(out < 0, low-plants.min(0), plants.max(0)-high).clip(BLEND)+BLEND        # outer end of the strip, in x and y
    blend = np.minimum(BLEND, [(.85*away+np.hypot(*(near-p[:2]).T)).min() for p in edge])
    foot = np.array([ground(x, y) for x, y in edge[:, :2]+reach*out])          # beyond the height grid it stays the same outwards
    rows = []
    for t in np.linspace(0, 1, ROWS+1):
        fall = t*t*(3-2*t)
        rows.append(np.c_[edge[:, :2]+t*blend[:, None]*out, edge[:, 2]*(1-fall)+foot*fall])
    count = int(np.ceil((reach.max()-BLEND)/STEP))
    for t in np.linspace(0, 1, count+1)[1:]:
        rows.append(np.c_[edge[:, :2]+((1-t)*blend[:, None]+t*reach)*out, foot])
    n, v = len(edge), np.concatenate(rows)
    f = [(j*n+i, (j+1)*n+i, (j+1)*n+(i+1) % n, j*n+(i+1) % n) for j in range(len(rows)-1) for i in range(n)]
    o = Instance('tree_line', (0, 0, 0))
    o.add('grass', 'grass', v.tolist(), f)
    o.finish()
