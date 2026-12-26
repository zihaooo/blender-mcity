"""Folds of a printed cloth, from the light on them: layout/fitted/prints/<name>_folds.json and <name>_light.png.

    .venv/bin/python scripts/measure/cloth_folds.py --sheet front_print --panel front --name front

The July sun stood high and almost along the wall, so a fold of a few millimetres shows as a bright and a dark stripe. In November the sun
stood low in front of it and the folds do not show. July against November is therefore the light on the folds, without the print.
The panel in layout/placements/prints.json says where to look, under folds:

    november         [camera, first g, last g] of the November passes that show the cloth
    directions       [across, MAP z, degrees]: directions of folds traced by hand, 0 = level, 90 = upright, falling to the right
    area             outline of the part with folds, [across, MAP z]
    shaded           outline of a part that lay in shadow in November: July alone is used there

The light goes off the print (prints.py). The relief whose slopes catch this light goes into the mesh (town_front/model.py).
"""
import argparse
import json

import cv2
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as solver

from prints import OUT, PLAN, chosen, inside, july, november, picture, points

STEP, GRID = .02, .04                   # metres: pictures, relief
SUN = np.array([.5655, .7986, .2058])   # to the July sun: right along the wall, up, out of the wall
DIRECT = .35                            # share of the direct sun in the light on the wall, in our scene


def blur(v, metres):
    return cv2.GaussianBlur(v, (0, 0), metres/STEP)


def grey(im):
    return np.maximum(im @ np.array([.2, .7, .1], 'f'), 1e-3).astype('f')


def even(v):
    """The pattern of a picture without its slow changes, as eight bits."""
    v = np.log(v+.02)
    v = v-blur(v, .5)
    return np.clip(v/np.sqrt(blur(v*v, .8)+1e-3)*50+128, 0, 255).astype('u1')


def passes(source, grid, normal, rows):
    """One picture for each pass."""
    views = source()
    return [picture(grid, normal, chosen(views, [row]))[0] for row in rows]


def stripes(summer, winter, shaded):
    """Logarithm of the light on the folds, and how far to trust it."""
    y, x = np.mgrid[:summer.shape[0], :summer.shape[1]].astype('f')
    out, trust = [], []
    for w in winter:
        flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        flow.setFinestScale(1)
        flow = flow.calc(even(summer), even(w), None)
        dx, dy = (blur(cv2.medianBlur(flow[..., i], 5), .12) for i in (0, 1))
        w = cv2.remap(w, x+dx, y+dy, 1)
        # July = a x November + b around every place, fitted again without the places far from this line.
        keep = np.ones_like(w)
        for _ in range(3):
            n = blur(keep, .44)
            mw, ms = blur(keep*w, .44)/n, blur(keep*summer, .44)/n
            a = np.clip((blur(keep*w*summer, .44)/n-mw*ms)/(blur(keep*w*w, .44)/n-mw*mw+4e-4), .2, 3)
            plain = np.maximum(a*w+ms-a*mw, .02)
            light = np.log((summer+.01)/(plain+.01))
            keep = 1/(1+(light/.08)**2)
        edge = blur(np.hypot(cv2.Sobel(np.log(plain+.02), 5, 1, 0), cv2.Sobel(np.log(plain+.02), 5, 0, 1)), .02)
        out.append(light)
        trust.append(1/(1+(edge/.35)**2))
    light, trust = np.median(out, axis=0), np.min(trust, axis=0)
    trust = np.where(np.abs(light) > .6, .1*trust, trust)+1e-5
    light = np.clip(light, -.5, .5)
    light -= blur(light*trust, .35)/blur(trust, .35)
    own = np.log(summer+.02)
    edge = np.abs(cv2.Sobel(blur(own, .02), 5, 1, 0))
    weight = 1/(1+(edge/.25)**2)+1e-5
    own = np.clip(own-blur(own*weight, .2)/blur(weight, .2), -.35, .35)
    return np.where(shaded > .5, own, light).astype('f'), np.where(shaded > .5, weight, trust).astype('f')


def along(light, trust, traced, x, z):
    """Only what runs in the direction of the folds. Three passes, from long and wide stripes to short and narrow ones."""
    near = np.exp(-.5*((x-traced[:, 0, None, None])**2+(z-traced[:, 1, None, None])**2)/.45**2)+1e-30
    way = blur((near*traced[:, 2, None, None]).sum(axis=0)/near.sum(axis=0), .25)
    angles, total = np.arange(8, 82, 3), np.zeros_like(light)
    for long, wide in ((.30, .014), (.20, .011), (.16, .010), (.13, .010)):
        rest, found = light-total, []
        for t in np.radians(angles):
            n = int(3*long/STEP)
            v, u = np.mgrid[-n:n+1, -n:n+1]*STEP
            k = np.exp(-.5*((u*np.cos(t)+v*np.sin(t))/long)**2-.5*((v*np.cos(t)-u*np.sin(t))/wide)**2).astype('f')
            n = cv2.filter2D(trust, -1, k)
            found.append(cv2.filter2D(rest*trust, -1, k)/np.maximum(n, 1e-3)*np.clip(n/k.sum()/.08, 0, 1))
        found = np.stack(found)
        power = np.stack([blur(f*f, .12) for f in found])*np.exp(-.5*((angles[:, None, None]-way)/8)**2)
        j = np.clip((blur(angles[power.argmax(axis=0)].astype('f'), .1)-angles[0])/3, 0, len(angles)-1.001)
        i, t = j.astype(int)[None], j % 1
        best = np.take_along_axis(found, i, 0)[0]*(1-t)+np.take_along_axis(found, i+1, 0)[0]*t
        total += best*np.clip((np.sqrt(blur(best*best, .15))-.010)/.015, 0, 1)
    return total


def relief(light, x0, z0, wide, tall):
    """Heights in metres on a grid from (x0, z0): slope towards the sun = what the light says, and as flat and smooth as possible. Not above 15 mm."""
    n, m = round(wide/GRID)+1, round(tall/GRID)+1
    x, z = np.meshgrid(x0+np.arange(n)*GRID, z0+np.arange(m)*GRID)
    lit = np.maximum((np.exp(blur(light, .02))-1)/DIRECT+1, .05)
    lit = cv2.remap(lit.astype('f'), (x/STEP-.5).astype('f'), (light.shape[0]-z/STEP-.5).astype('f'), 1)
    step = lambda k: sp.diags([-np.ones(k-1), np.ones(k-1)], [0, 1], shape=(k-1, k))/GRID
    mean = lambda k: sp.diags([np.full(k-1, .5)]*2, [0, 1], shape=(k-1, k))
    bend = lambda k: sp.diags([np.ones(k-1), np.full(k, -2.), np.ones(k-1)], [-1, 0, 1])/GRID**2
    slope = SUN[0]*sp.kron(mean(m), step(n))+SUN[1]*sp.kron(step(m), mean(n))
    curve = sp.kron(sp.identity(m), bend(n))+sp.kron(bend(m), sp.identity(n))
    wanted = sp.kron(mean(m), mean(n)) @ (SUN[2]*(1-lit)).ravel()
    high = solver.spsolve((slope.T@slope+4.**2*sp.identity(n*m)+.0015**2*curve.T@curve).tocsc(), slope.T@wanted).reshape(m, n)
    return .015*np.tanh(high/.015)


def main(sheet, panel, name):
    row = json.loads(PLAN.read_text())[sheet]['panels'][panel]
    plan, foot = row['folds'], row['height'][0]
    grid, normal = points(row, STEP)
    shape = grid.shape[:2]
    up = lambda outline: [[x, z-foot] for x, z in outline]
    wide = max(x for x, _ in plan['area'])+.4
    part = slice(0, round(wide/STEP))
    grid = grid[:, part]
    x, z = np.meshgrid((np.arange(grid.shape[1])+.5)*STEP, foot+(shape[0]-np.arange(shape[0])-.5)*STEP)
    summer = np.median([grey(p) for p in passes(july, grid, normal, [v for v in row['views'] if v[0] in (1, 3)])], axis=0)
    winter = [grey(p) for p in passes(november, grid, normal, plan['november'])]
    light, trust = stripes(summer, winter, inside(up(plan['shaded']), STEP, shape)[:, part])
    area = inside(up(plan['area']), STEP, shape, .12/STEP)[:, part]
    light = along(light, trust*(area > .01)+1e-5, np.array(plan['directions'], 'f'), x, z)*area
    heights = relief(light, 0., 0., wide-GRID, shape[0]*STEP)
    full = np.ones(shape, 'f')
    full[:, part] = np.exp(light)
    cv2.imwrite(str(OUT/f'{name}_light.png'), np.clip(np.rint(full*128), 0, 255).astype('u1'))
    rows = ',\n'.join('  '+json.dumps(r, separators=(',', ':')) for r in np.rint(heights*1e4).astype(int).tolist())
    (OUT/f'{name}_folds.json').write_text(f'{{"about": "Heights of the folds in tenths of a millimetre, from the foot of the panel up. Written by '
                                          f'scripts/measure/cloth_folds.py", "step": {GRID}, "rows": [\n{rows}\n]}}\n')
    low, high = np.percentile(heights, [1, 99])*1e3
    print(f'{name}: light {np.exp(light).min():.2f} to {np.exp(light).max():.2f}, folds {low:.1f} to {high:.1f} mm')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sheet', required=True)
    ap.add_argument('--panel', required=True)
    ap.add_argument('--name', required=True, help='beginning of the names of the two files')
    a = ap.parse_args()
    main(a.sheet, a.panel, a.name)
