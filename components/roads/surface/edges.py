"""Measured road edges: a smooth offset from each design outline, and the bands that follow the edge.

layout/road_edges.json holds, for every outline, stations in metres along it:
  edge     [station, offset] knots of the pavement edge; positive is away from the road
  gravel   runs of [station, width] knots of the shoulder outside the edge
  curb     [from, to, width, top] of curb and gutter together, measured from the asphalt joint;
           width may be [station, width] knots where the gutter pan tapers;
           top is the width of the raised part with its sloped face (TOP if omitted, knots allowed), the rest is the pan
  height   [station, metres] knots of the curb top above the gutter joint, where it differs from the standard 11.5 cm;
           on a median the grass follows its curb, and where a walk meets the back of a curb it has the standard height
"""
import json

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
import shapely as sh

from mcity import ROOT

DATA = json.loads((ROOT/'layout/road_edges.json').read_text())
STEP = .05
TOP = .30      # raised part: from the foot of the sloped face to the back
CREST = .16    # its flat top
END = .35      # length over which a curb or shoulder runs out


def stations(ring, smooth=.5):
    """Even stations on a closed outline and its smoothed normals, left of travel."""
    s = np.arange(int(ring.length/STEP))*STEP
    xy = sh.get_coordinates(sh.line_interpolate_point(ring, s))
    line = gaussian_filter1d(xy, smooth/STEP, axis=0, mode='wrap')
    t = np.roll(line, -1, axis=0)-np.roll(line, 1, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return s, xy, np.c_[-t[:, 1], t[:, 0]]


def knots(points, s):
    points = np.array(points, float)
    if len(points) == 1:
        return np.full(len(s), points[0, 1])
    return PchipInterpolator(*points.T)(np.clip(s, points[0, 0], points[-1, 0]))


def beside(runs, where):
    """Another band goes on where this one ends."""
    return any(abs(end-where) < .5 for run in runs for end in run)


def fade(s, a, b, length, met=(False, False)):
    """1 within the run and 0 outside, with a short run-out at every free end. A run that reaches the end of the ring closes it."""
    lo = (s >= a-STEP/2)*1. if a <= STEP or met[0] else np.clip((s-a)/END, 0, 1)
    hi = np.ones(len(s)) if b >= length-.6 else (s < b-STEP/2)*1. if met[1] else np.clip((b-s)/END, 0, 1)
    return np.minimum(lo, hi)


def thin(curves, tolerance=.006):
    """Stations to keep so that every curve stays within the tolerance of its chords."""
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
            miss = np.maximum(miss, np.linalg.norm(r-t[:, None]*d, axis=1))
        k = a+1+int(miss.argmax())
        if miss.max() > tolerance or b-a > 400:
            keep[k] = True
            stack += [(a, k), (k, b)]
    return np.flatnonzero(keep[:-1])


def region(xy):
    """A valid area from a closed curve; tiny loops at tight noses are dropped."""
    area = sh.make_valid(sh.Polygon(xy))
    parts = [p for p in sh.get_parts(area) if p.geom_type == 'Polygon']
    big = max(p.area for p in parts)
    return sh.union_all([p for p in parts if p.area > .02*big])


def trace(name, ring):
    """Road side of the curb as an area, with its gutter, curb and gravel shoulder."""
    item = DATA['rings'].get(name)
    if item is None:
        return dict(area=sh.Polygon(ring), joint=sh.Polygon(ring), gutter=sh.Polygon(), curb=sh.Polygon(), gravel=sh.Polygon(), crest=sh.Polygon())
    s, xy, n = stations(ring)
    length = ring.length
    edge = knots(item['edge'], s)
    pan, top, gravel = (np.zeros(len(s)) for _ in range(3))
    whole = None
    curbs = [(*c, TOP)[:4] for c in item.get('curb', [])]
    stone = [(r[0][0], r[-1][0]) for r in item.get('gravel', [])]
    for a, b, width, head in curbs:
        taper = isinstance(width, list)
        width = knots(width, s) if taper else width
        head = np.minimum(knots(head, s) if isinstance(head, list) else head, width)
        f = fade(s, a, b, length, (any(c[1] == a for c in curbs) or beside(stone, a), any(c[0] == b for c in curbs) or beside(stone, b)))
        pan = np.maximum(pan, (width-head)*f)
        top = np.maximum(top, head*(f > 0))
        if a <= STEP and b >= length-.6 and not taper:
            whole = width-head, head
    for run in item.get('gravel', []):
        a, b = run[0][0], run[-1][0]
        cast = [c[:2] for c in curbs]
        gravel = np.maximum(gravel, knots(run, s)*fade(s, a, b, length, (beside(cast, a), beside(cast, b))))
    # Neighbouring castings of different width meet in a short taper.
    if len(curbs) > 1:
        pan = np.where(top > 0, gaussian_filter1d(pan, .25/STEP, mode='wrap'), pan)
    back = edge+pan+top
    behind = xy+n*(back+.12)[:, None]
    offsets = [edge, edge+pan, back, back+gravel, back-np.minimum(top, np.where(top > .2, CREST, top))]
    curves = [xy+n*o[:, None] for o in offsets]
    keep = thin(curves)
    joint, face, back, verge, crest = (region(c[keep]) for c in curves)
    if whole:   # noses are tighter than the casting is wide: offset the area instead
        side = -1 if sh.LinearRing(sh.get_coordinates(ring)).is_ccw else 1
        face = joint.buffer(side*whole[0])
        back = face.buffer(side*whole[1])
        verge = back
        crest = face.buffer(side*max(whole[1]-CREST, 0))
    return dict(area=face, behind=behind, joint=joint, gutter=joint.symmetric_difference(face), curb=face.symmetric_difference(back),
                gravel=back.symmetric_difference(verge), crest=crest)
