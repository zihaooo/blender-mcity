"""Measured road edges: a smooth offset from each design outline, and the bands that follow the edge.

layout/road_edges.json holds, for every outline, stations in metres along it:
  edge     [station, offset] knots of the pavement edge; positive is away from the road
  gravel   runs of [station, width] knots of the shoulder outside the edge
  curb     [from, to, width, top] of curb and gutter together, measured from the asphalt joint;
           width may be [station, width] knots where the gutter pan tapers;
           top is the width of the raised part with its sloped face (TOP if omitted, knots allowed), the rest is the pan
  height   [station, metres] knots of the curb top above the gutter joint, where it differs from the standard 11.5 cm;
           on a median the grass follows its curb, and where a walk meets the back of a curb it has the standard height
  ends     free ends of the curbs: the last casting is cut square at the station "at", and over the "length" before it
           the top runs down to "height" above the gutter joint; "photo" and "sure" say where it was read
  section  "square" on the town blocks, whose upright curbs have a sharp foot; all other upright curbs have a rounded one
  rolled   [from, to] stretches with the wide rolled section
  inlet    [from, to] stretches with the flat section round the casting of a vaned inlet; it goes before "rolled"
  sunk     hollows of the gutter at inlets: "depth" is how far the foot of the curb lies below the level gutter, as [station, metres].
           The gutter falls evenly to it from the joint, the top of the curb stays level; "photo" and "sure" as above
layout/fitted/curb_section.json adds what scripts/measure/curb_section.py measured at the open joints of the castings, as [station, metres] knots:
  fall     how far the foot of the curb lies below the gutter joint all along the street; a hollow goes before it. On such a ring the ground is
           level across gutter and curb, so that all heights count from the joint; see level_curbs() in layout.py
  height   as above, in place of the hand-made values
  face     shift of foot and face against the section below, positive away from the road; joint and back stay
  fill     only on a median: outlines of flush concrete that was cast with the gutter, up to a slab beside it; "photo" and "sure" as above
"section" holds the cross-sections of the curbs. "levels" are shares of the height, from the foot up. They are reached at the given places:
  upright, square  metres from the line where face and flat top would meet, positive towards the back
  rolled, inlet    shares of the width of the raised part, from its front
What the layout gives to the raised part in front of the foot is ground and belongs to the pan.
"across": "joint" in a ring: the widths of its curb count at right angles to the joint with the road, else to the ring. Needed at a nose with
varying widths.
"returns" holds the curbs that turn away from the street and run down, drawn by curb_returns() in layout.py:
  ring, from  the street curb and the station where the return leaves its foot line
  foot, back  line where the face meets the ground in front, and rear edge of the top, in MAP metres, drawn on from that place
  run         length at the end over which the top goes down: to the walk of the "ramp", or in open ground to the height "end"
  pan         outline of the gutter pan that belongs to the casting; it may reach under the asphalt and the curb
"""
from functools import lru_cache
import json

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
import shapely as sh

from mcity import ROOT

DATA = json.loads((ROOT/'layout/road_edges.json').read_text())
for _name, _found in json.loads((ROOT/'layout/fitted/curb_section.json').read_text())['rings'].items():
    DATA['rings'][_name].update(_found)
STEP = .05
TOP = .30      # raised part: from the foot of the sloped face to the back
CREST = .16    # its flat top, where the ring has no `crest` of its own
FACE = .04     # least width of the sloped face; a narrow curb gives up flat top for it
END = .35      # length over which a shoulder runs out
CHANGE = .5    # smoothing length, in metres, where one section changes to the other; half of it at an inlet
NOSE = .4      # radius up to which notches in the curb lines are filled at a nose that is tighter than the casting is wide


def stations(ring, smooth=.5):
    """Even stations on a closed outline and its smoothed normals, left of travel."""
    s = np.arange(int(ring.length/STEP))*STEP
    xy = sh.get_coordinates(sh.line_interpolate_point(ring, s))
    line = gaussian_filter1d(xy, smooth/STEP, axis=0, mode='wrap')
    t = np.roll(line, -1, axis=0)-np.roll(line, 1, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return s, xy, np.c_[-t[:, 1], t[:, 0]]


def knots(points, s, around=None):
    """Smooth values between [station, value] knots. On a closed outline of the length around, the last knot joins the first."""
    points = np.array(points, float)
    if len(points) == 1:
        return np.full(len(s), points[0, 1])
    if around:
        points = np.vstack([points[-2:]-[around, 0], points, points[:2]+[around, 0]])
    return PchipInterpolator(*points.T)(np.clip(s, points[0, 0], points[-1, 0]))


def sideways(item, xy, n, edge):
    """The joint with the road, and the directions in which the widths of the curb count from it."""
    joint = xy+n*edge[:, None]
    if item.get('across') == 'joint':            # at a nose the ring and the joint run in different directions
        line = gaussian_filter1d(joint, .15/STEP, axis=0, mode='wrap')
        t = np.roll(line, -1, axis=0)-np.roll(line, 1, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        n = np.c_[-t[:, 1], t[:, 0]]
    return joint, n


def beside(runs, where):
    """Another band goes on where this one ends."""
    return any(abs(end-where) < .5 for run in runs for end in run)


def fade(s, a, b, length, met=(False, False)):
    """1 within the run and 0 outside, with a short run-out at every free end. A run that reaches the end of the ring closes it."""
    lo = (s >= a-STEP/2)*1. if a <= STEP or met[0] else np.clip((s-a)/END, 0, 1)
    hi = np.ones(len(s)) if b >= length-.6 else (s < b-STEP/2)*1. if met[1] else np.clip((b-s)/END, 0, 1)
    return np.minimum(lo, hi)


def flat(top, crest=CREST):
    """Width of the flat top of a raised part of this width."""
    return np.clip(top-FACE, 0, crest)


def levels(item, s, top, stretch=1):
    """Distance from the front of the raised part to the lines where the curb reaches the measured shares of its height; the first is its foot.
    An upright section is as wide as measured, in front of the flat top; `crest` of the ring gives its width where it is not the usual one. On a narrower face it is compressed, on a wider one it spreads out up to "stretch" times."""
    section = DATA['section']
    even = flat(top, knots(item['crest'], s) if 'crest' in item else CREST)
    run, room = top-even, even/2
    upright = np.array(section[item.get('section', 'upright')])[:, None]
    upright = run+upright*np.where(upright < 0, np.minimum(run/-upright[0], stretch), np.minimum(room/upright[-1], 1))
    out = upright
    for kind, change in (('rolled', CHANGE), ('inlet', CHANGE/2)):
        share = np.zeros(len(s))
        for a, b in item.get(kind, []):
            share[(s >= a) & (s <= b)] = 1
        out = out+gaussian_filter1d(share, change/STEP, mode='wrap')*(np.array(section[kind])[:, None]*top-out)
    if 'face' in item:                                          # as far as pan and flat top have room for it
        out = out+np.clip(knots(item['face'], s), -out[0], np.maximum(top-out[-1]-.03, 0))
    return out


def lowered(ends, s, top):
    """Height of a curb top that runs down towards its free ends."""
    for end in ends:
        share = np.clip(np.abs(s-end['at'])/end['length'], 0, 1)
        top = np.minimum(top, end['height']+share*(top-end['height']))
    return top


def thin(curves, tolerance=.006, bend=6, noise=.0008):
    """Stations to keep so that every curve stays within the tolerance of its chords, and arcs turn by at most bend degrees at a point."""
    slack = np.radians(bend)/8   # an arc that turns by an angle rises by an eighth of it over its chord
    n = len(curves[0])
    keep = np.zeros(n+1, bool)
    keep[[0, n]] = True
    curves = [np.vstack([c, c[:1]]) for c in curves]
    stack = [(0, n)]
    while stack:
        a, b = stack.pop()
        if b-a < 2:
            continue
        miss = np.zeros(b-a-1)
        for c in curves:
            d = c[b]-c[a]
            size = max(np.linalg.norm(d), 1e-9)
            r = c[a+1:b]-c[a]
            t = np.clip((r @ d)/size**2, 0, 1)
            miss = np.maximum(miss, np.linalg.norm(r-t[:, None]*d, axis=1)/np.clip(slack*size, noise, tolerance))
        k = a+1+int(miss.argmax())
        if miss.max() > 1 or b-a > 400:
            keep[k] = True
            stack += [(a, k), (k, b)]
    return np.flatnonzero(keep[:-1])


def region(xy):
    """A valid area from a closed curve; tiny loops at tight noses are dropped."""
    area = sh.make_valid(sh.Polygon(xy))
    parts = [p for p in sh.get_parts(area) if p.geom_type == 'Polygon']
    big = max(p.area for p in parts)
    return sh.union_all([p for p in parts if p.area > .02*big])


def soften(area, places):
    """The area with its notches at the given places filled up to the radius NOSE. Its tips stay, however narrow they are."""
    notches = sh.get_parts(area.buffer(NOSE).buffer(-NOSE).difference(area))
    return area.union(sh.union_all(notches[sh.intersects(notches, places)]))


@lru_cache(maxsize=None)
def trace(name, ring):
    """Road side of the curb as an area, with its gutter, curb and gravel shoulder. The answer is kept: do not change it."""
    item = DATA['rings'].get(name)
    if item is None:
        return dict(area=sh.Polygon(ring), joint=sh.Polygon(ring), gutter=sh.Polygon(), curb=sh.Polygon(), gravel=sh.Polygon(), folds=[], lines=[])
    s, xy, n = stations(ring)
    length = ring.length
    edge = knots(item['edge'], s, length)
    pan, top, gravel = (np.zeros(len(s)) for _ in range(3))
    whole = None
    curbs = [(*c, TOP)[:4] for c in item.get('curb', [])]
    for a, b, width, head in curbs:
        taper = isinstance(width, list)
        width = knots(width, s) if taper else width
        head = np.minimum(knots(head, s) if isinstance(head, list) else head, width)
        on = fade(s, a, b, length, (True, True))
        pan = np.maximum(pan, (width-head)*on)
        top = np.maximum(top, head*on)
        if a <= STEP and b >= length-.6 and not taper:
            whole = width-head, head
    for run in item.get('gravel', []):
        a, b = run[0][0], run[-1][0]
        spans = [c[:2] for c in curbs]
        gravel = np.maximum(gravel, knots(run, s)*fade(s, a, b, length, (beside(spans, a), beside(spans, b))))
    # Neighbouring castings of different width meet in a short taper.
    if len(curbs) > 1:
        cast, full = (gaussian_filter1d(v, .25/STEP, mode='wrap') for v in (pan, (top > 0)*1.))
        pan = np.divide(cast, full, out=pan, where=top > 0)   # by the share of concrete, so that a pan keeps its width at a free end
    # At a free end the raised part stops one station before the pan. Otherwise its tip would run across the pan to the asphalt.
    for step in (1, -1):
        last = (top == 0) & (np.roll(top, step) > 0)
        pan[last] = np.maximum(np.roll(edge+pan, step)-edge, 0)[last]
    back = edge+pan+top
    verge = np.maximum(back, np.where(top > 0, back, edge)+gravel)
    foot, *across = edge+pan+levels(item, s, top)
    offsets = [edge, foot, back, verge, *across]
    joint, n = sideways(item, xy, n, edge)
    behind = joint+n*(back+.12-edge)[:, None]
    curves = [joint+n*(o-edge)[:, None] for o in offsets]
    # The slope of the top begins at a line across the casting.
    folds = []
    for end in item.get('ends', []):
        starts, stops = (any(abs(end['at']-c[i]) < STEP for c in curbs) for i in (0, 1))
        if starts == stops:
            raise ValueError(f"{name}: station {end['at']} in 'ends' is not the free end of one curb")
        inward = 1 if starts else -1
        k = int(round((end['at']+inward*end['length'])/STEP)) % len(s)
        folds.append(sh.LineString([curves[1][k]-.02*n[k], curves[2][k]+.02*n[k]]))
    # The gutter bends at the measured places of a hollow, and where its fall or the height of the curb changes.
    bends = [q for key in ('fall', 'height') for q in item[key] if top[int(round(q[0]/STEP)) % len(s)] > 0] if 'fall' in item else []
    for run in [*(r['depth'] for r in item.get('sunk', [])), bends]:
        at = [int(round(place/STEP)) % len(s) for place, _ in run]
        folds += [sh.LineString([curves[0][k], curves[1][k], curves[2][k]]) for k in at]
    keep = thin(curves)
    joint, face, back, verge, *lines = (region(c[keep]) for c in curves)
    if whole:   # noses are tighter than the casting is wide: offset the area instead
        side = -1 if sh.LinearRing(sh.get_coordinates(ring)).is_ccw else 1
        face, *lines = (joint.buffer(side*(whole[0]+d)) for d in levels(item, s, top)[:, 0])
        back = joint.buffer(side*sum(whole))
        verge = back
    else:   # here the lines behind the joint stand still or run backwards, which leaves a kink
        advance = ((np.roll(curves[2], -1, axis=0)-np.roll(curves[2], 1, axis=0))*np.c_[n[:, 1], -n[:, 0]]).sum(axis=1)
        tight = (advance < .15*2*STEP) & (top > 0)
        if tight.any():
            places = sh.MultiPoint(curves[2][tight]).buffer(.5)
            face, back, verge, *lines = (soften(a, places) for a in (face, back, verge, *lines))
    return dict(area=face, behind=behind, line=curves[0], back=curves[2], away=n, raised=top > 0, joint=joint, gutter=joint.symmetric_difference(face), curb=face.symmetric_difference(back),
                gravel=back.symmetric_difference(verge), folds=folds,
                lines=[(sh.boundary(a), share) for a, share in zip((face, *lines, back), (*DATA['section']['levels'], 1))])
