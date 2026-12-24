"""Backgrounds / tree line. The woodland beyond the fence, landmarks from layout/placements/vegetation.json, the rest from layout/fitted/woodland.json. Dimensions in metres."""
from mcity.blender.parts import Instance, np

EDGE = -73.      # west border of the terrain mesh
STEP = 6.


def woodland(plan):
    from components.vegetation.tree.model import plant
    rows = plan['landmarks']+plan['outside']
    for row in rows:
        plant('tree_line', row)
    verge([r for r in rows if r[2] < EDGE])


def verge(rows):
    """Grass under the trees that stand west of the terrain mesh, level with its border."""
    from components.vegetation.tree.model import ground
    if not rows:
        return
    low, high = min(r[3] for r in rows)-12, max(r[3] for r in rows)+12
    xs = np.linspace(min(r[2] for r in rows)-8, EDGE, 6)
    ys = np.linspace(low, high, int((high-low)/STEP)+1)
    o = Instance('tree_line',(0, 0, 0))
    v = [(x, y, ground(x, y)-.02) for y in ys for x in xs]
    n = len(xs)
    f = [(j*n+i, j*n+i+1, j*n+n+i+1, j*n+n+i) for j in range(len(ys)-1) for i in range(n-1)]
    o.add('grass', 'grass', v, f)
    o.finish()
