"""Backgrounds / tree line. The woodland beyond the fence, landmarks from layout/placements/vegetation.json, the rest from layout/fitted/woodland.json. Dimensions in metres."""
from mcity.blender.parts import Instance, np

EDGE = -73.      # west border of the terrain mesh
SOUTH = -74.     # south border of the terrain mesh
STEP = 6.


def woodland(plan):
    from components.vegetation.tree.model import plant
    rows = plan['landmarks']+plan['outside']
    for row in rows:
        plant('tree_line', row)
    verge([r for r in rows if r[2] < EDGE], [r for r in rows if r[2] >= EDGE and r[3] < SOUTH])


def verge(west, south):
    """Grass under the trees that stand west or south of the terrain mesh, level with its border."""
    from components.vegetation.tree.model import ground
    v, f = [], []
    def strip(xs, ys):
        n, k = len(xs), len(v)
        v.extend((x, y, ground(x, y)-.02) for y in ys for x in xs)
        f.extend((k+j*n+i, k+j*n+i+1, k+j*n+n+i+1, k+j*n+n+i) for j in range(len(ys)-1) for i in range(n-1))
    if west:
        low, high = min(r[3] for r in west)-12, max(r[3] for r in west)+12
        strip(np.linspace(min(r[2] for r in west)-8, EDGE, 6), np.linspace(low, high, int((high-low)/STEP)+1))
    if south:
        low, right = min(r[3] for r in south)-12, max(r[2] for r in south)+12
        strip(np.linspace(EDGE, right, int((right-EDGE)/STEP)+1), np.linspace(low, SOUTH, 6))
    if f:
        o = Instance('tree_line',(0, 0, 0))
        o.add('grass', 'grass', v, f)
        o.finish()
