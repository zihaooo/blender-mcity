"""How much dirt lies in each groove of the rumble strip and on the ridges beside it, read in the overhead map of July.

The rows of single slabs lie up to 7 cm beside the rule of rumble_strip, so each row is first looked for in the map; its dirt is laid at the rule.
Every place is compared with the lane beside it, so the light of the day, the darkening of the lens and the seams between photos cancel out.
What the cleaner ridges nearby show counts as clean concrete. Places in the shadow of a gantry, at the seam of two photos or below an object take the
median of their neighbours.
Writes layout/fitted/groove_dirt.json, laid by components/road/detail/dirt/shapes.py. Run it again after a change of rumble_strip in layout/roads.json.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from components.road.surface.rumble import PLAN, centre, grooves
from mcity import ROOT

CORNER, RES = (-52, -42), 80
CODE = np.arange(256)/255
LINEAR = np.where(CODE <= .04045, CODE/12.92, ((CODE+.055)/1.055)**2.4).astype('f')
ACROSS = -1.2, -.65, 0., .65                    # places from west to east, in half lengths of a groove from its middle; the first lies at its foot
WIDE = np.arange(-.04, .041, .0125)             # around each of them
LANE = np.arange(.50, .85, .0125)               # beside the edge line
SHIFTS = np.arange(-.08, .081, .02)
AROUND, CLEAN = 5., 75                          # metres to each side, and the percentile of the ridges there that counts as clean concrete
NOTHING, FULL = .05, .55                        # loss of brightness that is only texture and shade; loss in a groove full of dirt
SHADOW = .75                                    # a lane darker than this against its surroundings lies in a shadow
SEAM = .15                                      # step in the brightness of the lane where one photo ends and the next begins; else it is .04 to .07
OBJECT = .70                                    # a drum or a sign: loses more than any dirt, or is this much redder than the lane


def places():
    """Middle, half size along the road, half length of the groove and whether it is a groove, for every groove and ridge from south to north. A row of
    grooves begins and ends with a ridge."""
    y, length = grooves()
    half = PLAN['pitch']/2
    first = np.diff(y, prepend=-np.inf) > 1.5*PLAN['pitch']
    ridge, beside = np.r_[y[first]-half, y+half], np.r_[length[first], length]
    out = np.r_[np.c_[y, np.full(len(y), .4*PLAN['width']), length, np.ones(len(y))],
                np.c_[ridge, np.full(len(ridge), half-PLAN['width']/2), beside, np.zeros(len(ridge))]]
    return out[np.argsort(out[:, 0])].T


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('map', type=Path, help='overhead map of July, 80 pixels per metre, from (-52, -42)')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/groove_dirt.json')
    ap.add_argument('--raw', type=Path, help='also save the brightness against the lane, for checks')
    opts = ap.parse_args()
    photo = np.load(opts.map, mmap_mode='r')
    y, half, length, groove = places()
    groove = groove > 0

    def tone(y, across, reach=.035):
        """Median colour, linear, of the places across, reach to both sides of y; nan where the map has no picture."""
        north = np.repeat((y+np.arange(-reach, reach+.001, .0125))[:, None], len(across), 1)
        pixel = (np.stack([centre(north)+across, north], 2)-CORNER)*RES-.5
        low, high = np.floor(pixel.reshape(-1, 2).min(0)).astype(int), np.ceil(pixel.reshape(-1, 2).max(0)).astype(int)+2
        code = np.ascontiguousarray(photo[low[1]:high[1], low[0]:high[0]])
        colour = cv2.remap(LINEAR[code], *np.moveaxis((pixel-low).astype('f'), 2, 0), cv2.INTER_LINEAR)
        colour[cv2.remap(code.max(2), *np.moveaxis((pixel-low).astype('f'), 2, 0), cv2.INTER_NEAREST) < 9] = np.nan
        return np.nanmedian(colour.reshape(-1, 3), 0)
    seen = y.copy()                             # where the places lie in the map
    for row in np.split(np.arange(len(y)), np.flatnonzero(np.diff(groove.astype(int)) == 0)+1):
        contrast = [np.nanmean([np.log(tone(q+way, WIDE).mean())*(-1 if g else 1) for q, g in zip(y[row], groove[row])]) for way in SHIFTS]
        if np.nanmax(contrast)-np.nanmedian(contrast) > .02:
            seen[row] += SHIFTS[np.nanargmax(contrast)]
    lane = np.array([tone(q, LANE) for q in seen])
    read = np.array([[tone(q, a*h+WIDE) for a in ACROSS] for q, h in zip(seen, length)])/lane[:, None]
    grey, light = read.mean(2), lane.mean(1)
    near = [np.abs(y-q) < AROUND for q in y]
    clean = np.array([np.nanpercentile(grey[n & ~groove, 1:], CLEAN) for n in near])
    share = ((1-grey/clean[:, None]-NOTHING)/(FULL-NOTHING)).clip(0, 1)
    bad = light < SHADOW*np.array([np.nanmedian(light[n]) for n in near])
    bad |= ~np.isfinite(share).all(1) | (1-grey/clean[:, None] > OBJECT).any(1) | (read[:, :, 2]/read[:, :, 1] > 1+OBJECT).any(1)
    bad = np.convolve(bad, np.ones(5), 'same') > 0
    step = np.abs(np.log(light[2:]/light[:-2])) > SEAM
    bad[1:-1] |= np.convolve(step, np.ones(3))[:len(step)] > 0  # a seam lies aslant: it meets the strip up to two places north of the lane
    for kind in (groove, ~groove):
        good = np.flatnonzero(kind & ~bad)
        for i in np.flatnonzero(kind & bad):
            share[i] = np.median(share[good[np.argsort(np.abs(good-i), kind='stable')[:7]]], 0)
    if opts.raw:
        np.savez_compressed(opts.raw, y=y, seen=seen, groove=groove, read=read, lane=lane, clean=clean, share=share, bad=bad)
    lines = [json.dumps([*np.round([a, b, h], 3).tolist(), *s.round(2).tolist()]) for a, b, h, s in zip(y, half, length, share)]
    opts.output.write_text(json.dumps({
        'about': 'Dirt in the rumble strip. One row for each groove and each ridge: y of its middle, half its size along the road, half the length of the '
                 'groove, and the share of dirt, 0 to 1, at the places across, which count in half lengths. Written by scripts/measure/groove_dirt.py from the July map.', 'across': ACROSS})[:-1]
        + ', "places": [\n '+',\n '.join(lines)+']}\n')
    print(groove.sum(), 'grooves,', bad.sum(), 'places filled from their neighbours; mean share in the grooves %.2f, on the ridges %.2f' % (share[groove, 1:].mean(), share[~groove, 1:].mean()))


if __name__ == '__main__':
    main()
