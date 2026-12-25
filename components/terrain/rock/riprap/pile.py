"""Misc / riprap. Lays stones on the ground until they reach the measured height. Only numpy, so that it can be tried without Blender.

The heights live on a grid of 2 cm along the ditch: `now` is the surface at each step, `goal` the measured top. Every stone rests on what
lies below it: a part of its underside is sunk in, so nothing floats. The large measured stones come last, on the stones that carry them.
"""
import numpy as np

from components.terrain.rock.riprap.shapes import BLOCK

CELL = .02
SUNK = .30              # share of the underside that lies below the surface it rests on
LOOSE = .035            # how far loose stones may stand above the ground where nothing higher was measured
THIN = .05              # least height of a full bed of stones above the ground
SMALL = .12             # width below which a stone gets a simple shape


def inside(points, ring):
    """Whether points (n, 2) lie in the outline."""
    a, b = np.asarray(ring, float), np.roll(np.asarray(ring, float), -1, 0)
    x, y = points[:, 0, None], points[:, 1, None]
    with np.errstate(divide='ignore', invalid='ignore'):
        cross = (a[:, 1] > y) != (b[:, 1] > y)
        left = x < (b[:, 0]-a[:, 0])*(y-a[:, 1])/(b[:, 1]-a[:, 1])+a[:, 0]
    return (cross & left).sum(1) % 2 == 1


def rim_distance(points, ring):
    """Distance of points (n, 2) to the outline."""
    a = np.asarray(ring, float)
    d = np.roll(a, -1, 0)-a
    t = np.clip(((points[:, None]-a)*d).sum(2)/(d*d).sum(1), 0, 1)
    return np.linalg.norm(points[:, None]-a-t[..., None]*d, axis=2).min(1)


def turned(turn):
    """Matrix of Blender's XYZ angles."""
    (a, b, c), (d, e, f) = np.cos(turn), np.sin(turn)
    return np.array([[b*c, d*e*c-a*f, a*e*c+d*f], [b*f, d*e*f+a*c, a*e*f-d*c], [-e, d*b, a*b]])


class Pile:
    def __init__(self, low, shape, ground, goal, closed, forms, rng):
        self.low, self.now, self.goal, self.forms, self.rng = np.asarray(low), ground.copy(), goal, forms, rng
        self.closed, self.shape, self.laid, self.bare = closed, shape, [], ground

    def lay(self, at, pick, size, turn):
        """Heights of this stone at its place: slices of the grid, underside, top and footprint; and how high its middle lies."""
        reach = np.linalg.norm(BLOCK*size)+CELL
        first = np.maximum(np.floor((at-reach-self.low)/CELL).astype(int), 0)
        last = np.minimum(np.ceil((at+reach-self.low)/CELL).astype(int), self.shape[::-1])
        if (last-first < 2).any():
            return None
        x, y = np.meshgrid(*(np.arange(first[k], last[k])*CELL+CELL/2+self.low[k]-at[k] for k in (0, 1)))
        normal, offset = self.forms[pick][2]
        normal = normal/size @ turned(turn).T
        room = offset-x[..., None]*normal[:, 0]-y[..., None]*normal[:, 1]
        up, down, side = normal[:, 2] > 1e-6, normal[:, 2] < -1e-6, abs(normal[:, 2]) <= 1e-6
        top, foot = (room[..., up]/normal[up, 2]).min(2), (room[..., down]/normal[down, 2]).max(2)
        on = (top > foot) & (room[..., side] >= 0).all(2)
        if on.sum() < 3:
            return None
        part = (slice(first[1], last[1]), slice(first[0], last[0]))
        return part, foot, top, on, np.quantile((self.now[part]-foot)[on], 1-SUNK)

    def put(self, at, pick, size, turn, laid, height, kind):
        part, _, top, on, _ = laid
        self.now[part] = np.where(on, np.maximum(self.now[part], top+height), self.now[part])
        self.laid.append((*at, height, pick, *size, *turn, kind))

    def proportions(self, width, flat=1.):
        """Length, width and height factors of a stone of this mean width. flat: factor on the height."""
        return width*self.rng.uniform((1., .85, .75), (1.4, 1.1, 1.2))*(1., 1., flat)

    def lying(self, tilt=.35):
        return np.array([*self.rng.normal(size=2)*tilt, self.rng.uniform(0, 2*np.pi)])

    def shapes(self, width):
        """Small stones take one of the simple shapes, the second half of all."""
        half = len(self.forms)//2
        return int(self.rng.integers(half))+(half if width < SMALL else 0)

    def fill(self, area, sizes, cover, kind, most, loose, small=1.6, flat=1., tilt=.35):
        """Stones where the surface lies lowest against the goal. cover: share of the area that gets stones. small: above 1.3 small sizes
        are more frequent than large ones.
        loose: single stones at chance places on the ground, not a pile up to the measured height.
        flat, tilt: factor on the height of the stones, and how far they lean, for stones that lie on their broad side."""
        area = area & np.isfinite(self.goal)
        wanted, done, count = area.sum()*cover, np.zeros(self.shape, bool), 0
        if loose:
            self.goal[area] = np.maximum(self.goal, self.bare+LOOSE)[area]
        chance = self.rng.random(self.shape)*(.05 if loose else 0.)
        covered = np.zeros(self.shape, bool)
        while count < most and covered.sum() < wanted*(1 if loose else 1.6):
            lack = np.where(area & ~done, self.goal-self.now+chance, -9)
            j, i = np.unravel_index(lack.argmax(), self.shape)
            if lack[j, i] < .025:
                break
            at = self.low+(np.array([i, j])+self.rng.random(2))*CELL
            best = None
            for _ in range(7):
                low, high = sizes
                width = low*(high/low)**self.rng.beta(1.3, small)
                pick, size, turn = self.shapes(width), self.proportions(width, flat), self.lying(tilt)
                laid = self.lay(at, pick, size, turn)
                if laid is None:
                    continue
                part, _, top, on, height = laid
                if self.closed[part][on].any():
                    continue
                over = (np.maximum(top+height, self.now[part])-self.goal[part])[on]
                over = over[np.isfinite(over)]
                if not len(over) or not area[part][on].mean() > .72:
                    continue
                miss = np.abs(over).mean()+np.maximum(over-.035, 0).mean()-.35*width
                if np.quantile(over, .9) < .04+.15*width and (best is None or miss < best[0]):
                    best = miss, pick, size, turn, laid
            if best is None:
                done[max(j-1, 0):j+2, max(i-1, 0):i+2] = True
                continue
            _, pick, size, turn, laid = best
            self.put(at, pick, size, turn, laid, laid[4], kind)
            covered[laid[0]] |= laid[3]
            done[j, i] = True
            count += 1
        return count

    def large(self, at, middle, width, height):
        """A measured stone. Returns how far it lies from its measured height."""
        best = None
        for _ in range(40):
            pick, turn = self.shapes(width), self.lying(.2)
            size = np.array([width, width*self.rng.uniform(.95, 1.2), height/(2*BLOCK[2])*1.05])
            laid = self.lay(at, pick, size, turn)
            if laid is not None and (best is None or abs(laid[4]-middle) < abs(best[3][4]-middle)):
                best = pick, size, turn, laid
        pick, size, turn, laid = best
        rest = laid[4]
        lie = float(np.clip(middle, rest-.3*height, rest))      # it may sink in further, but never hang above what carries it
        self.put(at, pick, size, turn, laid, lie, 1)
        return lie-middle


def stones(plan, top, ground, forms):
    """All stones: rows of x, y (along and across the ditch), height of the middle, shape, size (3), turn (3), kind; and a report.
    kind: 0 filled in, 1 measured, 2 strip beside the slab. ground(points): height of the ground at points along and across the ditch."""
    rng = np.random.default_rng(plan['seed'])
    along = np.array(plan['along'])/np.linalg.norm(plan['along'])
    away = np.array([(one['x'], one['y']) for one in plan['large']])-plan['origin']
    big_at = np.c_[away @ along, away @ [along[1], -along[0]]]
    ring, strip = np.array(plan['outline']), plan['strip']['outline']
    every = np.concatenate([ring, strip])
    low = np.floor(every.min(0)/CELL-5)*CELL
    w, h = np.ceil((every.max(0)-low)/CELL+5).astype(int)
    s, d = np.meshgrid(np.arange(w)*CELL+CELL/2+low[0], np.arange(h)*CELL+CELL/2+low[1])
    at = np.c_[s.ravel(), d.ravel()]
    field = ground(at).reshape(h, w)
    rows = np.array([[np.nan if v is None else v/1000 for v in row] for row in top['rows']])
    j, i = (((d-top['across'])/top['cell']).astype(int), ((s-top['along'])/top['cell']).astype(int))
    held = (j >= 0) & (j < rows.shape[0]) & (i >= 0) & (i < rows.shape[1]) & (s >= top['along']) & (d >= top['across'])
    goal = np.full((h, w), np.nan)
    goal[held] = rows[j[held], i[held]]
    area = inside(at, ring).reshape(h, w)
    beside = inside(at, strip).reshape(h, w) & ~area
    zones = [z | {'at': area if 'outline' not in z else area & inside(at, z['outline']).reshape(h, w), 'kind': 0} for z in plan['zones']]
    zones.append(plan['strip'] | {'name': 'strip', 'at': beside, 'kind': 2})
    for z in plan['bare']:
        area &= ~inside(at, z['outline']).reshape(h, w)
    area |= beside
    goal[inside(at, plan['hidden']['outline']).reshape(h, w)] = np.nan
    unseen = area & ~np.isfinite(goal)
    # Unseen places continue the seen heights around them and run out towards the outline
    if unseen.any():
        known = np.argwhere(area & np.isfinite(goal))[::7]
        rise = (goal-field)[tuple(known.T)]
        for a in np.array_split(np.argwhere(unseen), unseen.sum()//500+1):
            weight = 1/(((a[:, None]-known)**2).sum(2)+25.)**2
            fade = np.clip(rim_distance(at[a[:, 0]*w+a[:, 1]], ring)/.5, .15, 1)
            goal[tuple(a.T)] = field[tuple(a.T)]+np.maximum(np.clip((weight*rise).sum(1)/weight.sum(1), .04, .35)*fade, .06)
    pipe = plan['pipe']
    closed = inside(at, pipe['flare']).reshape(h, w)
    barrel = (s < pipe['barrel'][0]) & (s > pipe['barrel'][1]) & (abs(d) < pipe['half'])
    beyond = np.hypot(np.maximum(abs(d)-.25, 0), np.maximum(pipe['barrel'][1]-s, 0))
    cover = pipe['crown']+pipe['cover']-beyond                  # the unseen part of the pipe lies under stones, at a slope of 1
    goal = np.where(unseen & (s < pipe['barrel'][0]), np.maximum(goal, cover), goal)
    arch = pipe['crown']-pipe['rise']*(1-np.sqrt(np.clip(1-(d/pipe['half'])**2, 0, 1)))
    wall = pipe['wall'][0]+(pipe['wall'][1]-pipe['wall'][0])*np.clip(s/pipe['barrel'][0], 0, 1)
    for z in zones:                                             # a full bed of stones is at least one small stone thick, out to its edge
        if z['cover'] >= 1:
            goal[z['at']] = np.fmax(goal, field+THIN)[z['at']]
    pile = Pile(low, (h, w), np.where(barrel, np.maximum(field, arch), np.where(closed, wall, field)), goal, closed, forms, rng)
    big = np.zeros((h, w), bool)
    for one, (u, v) in zip(plan['large'], big_at):              # room for the measured stones: what carries them ends at their underside
        near = np.hypot(s-u, d-v) < one['width']*.42
        goal[near] = np.minimum(goal[near], one['z']-one['height']*.38)
        big |= near
    count, free = {}, area & ~closed
    for z in reversed(zones):                                   # a later zone lies over the earlier ones
        fine, coarse = z['sizes']
        loose, where, share = z['cover'] < 1, free & z['at'], z.get('coarse', .5)
        lie = {k: z[k] for k in ('flat', 'tilt') if k in z}
        first = pile.fill(where, (.6*coarse+.4*fine, coarse), share*z['cover'], z['kind'], plan['most']-len(pile.laid), loose, **lie)
        rest = pile.fill(where, z['sizes'], z['cover'], z['kind'], plan['most']-len(pile.laid), loose, z.get('small', 1.6), **lie)
        count[z['name']] = first, rest
        free &= ~z['at']
    off = [pile.large(p, one['z'], one['width'], one['height']) for one, p in zip(plan['large'], big_at)]
    seen = area & ~unseen & ~big & ~closed
    gap = (pile.now-goal)[seen]
    return np.array(pile.laid), dict(count=count, off=off, unseen=float(unseen.sum()*CELL**2), area=float(area.sum()*CELL**2),
                                     gap=np.percentile(gap, (5, 25, 50, 75, 95)).round(3).tolist(), pile=pile, area_map=area)
