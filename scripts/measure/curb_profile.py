"""Fall of the gutter, height of the curb and place of its face along every street, from the joints read by curb_section.py.
Writes layout/fitted/curb_section.json.

.venv/bin/python scripts/measure/curb_profile.py work/section_fit/*.json [--rings main_block ...] [--dry]

A curb is cast in one form over long stretches, so the measured section is smoothed: a weighted median over the joints of the same run and the same kind of
section, about ten metres to either side. A joint counts fully where both drives read the same, little where only one drive sees it, not at all where they contradict each other;
one bad joint moves nothing. Joints at dropped curbs and in the hollow of an inlet decide nothing. A stretch without a sure joint has the section of the
nearest one of its kind; a kind without any keeps the usual section. The values are heights of the real curb and do not depend on our ground."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.road.surface.edges import DATA, TOP, knots, levels, stations
from components.road.surface.layout import outlines
from components.road.surface.layout import CURB
from mcity import ROOT

TABLE = ROOT/'layout/fitted/curb_section.json'
KEYS = 'fall', 'rise', 'face'
SAME, SHARP = (1.2, 1.5, 2.), (1.6, 1.6, 3.)                    # largest difference of the drives, and largest open range of a reading, cm
CLEAR, FAINT, BLIND, PHOTOS = .07, .04, .024, 4                 # darkness of a clear joint, of one that a drive may read alone, that both must read; photos
REACH, LEAST = 10., 1.2                                         # metres to either side that decide together; weight that an answer needs
BARE = .06                                                      # a narrower pan is none, m
BEND = 7.                                                       # the same for the line of the foot, which follows the bends of the street
RAISED = 5.                                                     # a curb lower than this is dropped at a ramp, cm


def joint(found, bare):
    """Value and weight of fall, rise and face at one joint; found: the readings of the drives. bare: the curb stands in the road without a gutter:
    no fall, and a height that is hard to tell from the level of the road."""
    out = []
    for i, key in enumerate(KEYS):
        q = [r for r in found if r['photos'] >= PHOTOS and r['score'] > BLIND and r['open'][i] < SHARP[i]*(2 if bare else 1) and r['rise'] > RAISED/2]
        if bare and key == 'fall':
            out.append((0., 1.*(len(q) > 0)))
        elif len(q) == 2 and abs(q[0][key]-q[1][key]) < SAME[i]:
            out.append((np.mean([r[key] for r in q]), 1.))
        elif len(q) == 1 and q[0]['score'] > FAINT:
            out.append((q[0][key], .4 if q[0]['score'] > CLEAR else .2))
        else:
            out.append((0., 0.))
    return out


def along(s, values, weights, kind):
    """The section at every joint: weighted median of the joints near by with the same kind of section, nan without enough of them."""
    out = np.full(len(s), np.nan)
    order = np.argsort(values)
    for k, at in enumerate(s):
        w = (weights*np.clip(1.3-abs(s-at)/REACH, 0, 1)*(kind == kind[k]))[order]
        if w.sum() >= LEAST:
            share = (np.cumsum(w)-w/2)/w.sum()
            out[k] = np.interp([.3, .4, .5, .6, .7], share[w > 0], values[order][w > 0]).mean()
    return out


def foot_line(name, item, s, face, weights, kind):
    """Shift of the foot at every half metre, which gives the gutter a smooth width: a straight line through the joints of the same kind near by, fitted at every
    place. The widths of road_edges.json were read from above, at heights that were off, and scatter by some centimetres."""
    line = outlines()[name]
    at, _, _ = stations(line)
    drawn = np.zeros(len(at))
    for a, b, width, head in [(*c, TOP)[:4] for c in item['curb']]:
        width, head = (knots(v, at) if isinstance(v, list) else np.full(len(at), v) for v in (width, head))
        shape = levels({k: v for k, v in item.items() if k != 'face'}, at, np.minimum(head, width))[0]
        here = (at >= a) & (at <= b)
        drawn[here] = (width-np.minimum(head, width)+shape)[here]
    real = np.interp(s, at, drawn)+face
    out = []
    for q in np.unique(kind):
        good = np.flatnonzero((kind == q) & (weights > 0))
        if len(good) < 3:
            continue
        places = np.arange(s[good[0]], s[good[-1]]+.01, .5)
        shift = np.full(len(places), np.nan)
        for k, place in enumerate(places):
            near = np.clip(1.3-abs(s[good]-place)/BEND, 0, 1)*weights[good]
            if near.sum() < LEAST or (near > 0).sum() < 3:
                continue
            sure = np.ones(len(good))
            for _ in range(8):
                w = near*sure
                x = s[good]-place
                m, mx = (w*real[good]).sum()/w.sum(), (w*x).sum()/w.sum()
                slope = (w*(x-mx)*(real[good]-m)).sum()/((w*(x-mx)**2).sum()+25.)
                sure = 1/(1+((real[good]-m-slope*(x-mx))/.015)**2)
            shift[k] = m-slope*mx
        shift -= np.interp(places, at, drawn)
        for run in np.split(np.arange(len(places)), np.flatnonzero(np.diff(np.isfinite(shift).astype(int)))+1):
            if np.isfinite(shift[run[0]]):
                out += [[places[run[0]]-1.5, 0], *zip(places[run], shift[run]), [places[run[-1]]+1.5, 0]]
    if not out:
        return []
    out = np.array(sorted(map(tuple, out)))
    return straight(out[np.r_[True, np.diff(out[:, 0]) > .02]])


def straight(points, tolerance=.0025):
    """Leave out the knots that lie on the line between their neighbours."""
    points = np.array(points)
    keep = [0, len(points)-1]
    stack = [(0, len(points)-1)]
    while stack:
        a, b = stack.pop()
        if b-a > 1:
            miss = abs(points[a+1:b, 1]-np.interp(points[a+1:b, 0], points[[a, b], 0], points[[a, b], 1]))
            if miss.max() > tolerance:
                k = a+1+int(miss.argmax())
                keep.append(k)
                stack += [(a, k), (k, b)]
    return [[round(float(a), 2), round(float(b), 3)] for a, b in points[sorted(set(keep))]]


def pan(item, at):
    """Width of the gutter pan at a station."""
    c = next((c for c in item['curb'] if c[0] <= at <= c[1]), None)
    width, top = (float(np.interp(at, *np.array(v).T)) if isinstance(v, list) else v for v in (*c, TOP)[2:4]) if c else (1., 0.)
    return width-top


def ring(name, readings):
    """Knots of one street curb, or nothing without two sure joints."""
    s = np.array(sorted(readings))
    item, out = DATA['rings'][name], {}
    rows = np.array([joint(readings[a], pan(item, a) < BARE) for a in s])
    dropped = np.array([readings[a][0]['ours'][1] < RAISED for a in s])
    hollow = np.any([(s >= r['depth'][0][0]) & (s <= r['depth'][-1][0]) for r in item.get('sunk', [])] or [np.zeros(len(s), bool)], axis=0)
    # one kind of section between two of these places
    length = outlines()[name].length
    changes = sorted({min(float(q), round(length, 2)) for run in [*(c[:2] for c in item['curb']), *item.get('rolled', [])] for q in run})
    kind = np.searchsorted(changes, s)
    rolled = lambda at: any(a <= at <= b for a, b in item.get('rolled', []))
    even = not any(isinstance(v, list) for v in item['curb'][0][2:]) and len(item['curb']) == 1      # drawn as one offset all round
    if (rows[:, 0, 1]*rows[:, 1, 1] > 0).sum() < 2:
        return {}
    usual = {'fall': lambda at: 0., 'height': lambda at: float(np.interp(at, *np.array(item.get('height', [[0, CURB]])).T))}
    for i, key in enumerate(usual):
        real = along(s, rows[:, i, 0], rows[:, i, 1]*~(hollow | dropped), kind)/100
        points = []
        for q in np.unique(kind):
            here = np.flatnonzero(kind == q)
            lo, hi = ([-1e9, *changes, 1e9][q+k] for k in (0, 1))
            known = here[np.isfinite(real[here])]
            if len(known):
                value = np.interp(s[here], s[known], real[known])
            else:
                like = [k for k in np.flatnonzero(np.isfinite(real)) if rolled(s[k]) == rolled(s[here[0]])]
                value = np.interp(s[here], s[like], real[like], period=length) if like else np.array([usual[key](a) for a in s[here]])
            at = np.r_[lo+.3, s[here], hi-.3] if lo > -1e8 and hi < 1e8 else np.r_[s[here], hi-.3] if hi < 1e8 else np.r_[lo+.3, s[here]] if lo > -1e8 else s[here]
            points += zip(at, np.interp(at, s[here], value))
        points = np.array(sorted(points))
        points = points[np.r_[True, np.diff(points[:, 0]) > .02]]
        out[key] = straight(points)
    if not even and (face := foot_line(name, item, s, rows[:, 2, 0]/100, rows[:, 2, 1]*~(hollow | dropped), kind)):
        out['face'] = face
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('readings', type=Path, nargs='+')
    parser.add_argument('--rings', nargs='+', help='only these; the others keep their values')
    parser.add_argument('--dry', action='store_true', help='show the values, write nothing')
    opts = parser.parse_args()
    found = defaultdict(lambda: defaultdict(list))
    for file in opts.readings:
        for q in json.loads(file.read_text()):
            found[q['ring']][q['at']].append(q)
    table = json.loads(TABLE.read_text())
    for name in opts.rings or sorted(found):
        table['rings'].pop(name, None)
        if new := ring(name, found[name]):
            table['rings'][name] = new
        for key, points in new.items():
            print(f'{name:11} {key:6}', ' '.join(f'{a:.0f}:{100*v:.1f}' for a, v in points))
    table['note'] = ('Curbs measured at the open joints of their castings, [station, metres] along the outlines of road_edges.json; components/road/surface/edges.py '
                     'explains fall, height and face. Written by scripts/measure/curb_profile.py from the readings of curb_section.py. Never edit it by hand.')
    if not opts.dry:
        TABLE.write_text(json.dumps(table, separators=(',', ':')).replace('},"', '},\n"').replace('"rings":{', '"rings":{\n')+'\n')
