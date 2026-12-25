"""How far dust and loose stone reach from the gravel onto the asphalt, read along every gravel edge in the overhead map of July.

Each station looks at strips parallel to the edge: the tone of the asphalt 0.6 to 0.9 m inside, the tone of the gravel outside, and how much
of the way from one to the other the strips between have gone. Writes layout/fitted/edge_dust.json: runs of [x, y, width, strength].
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

from mcity import ROOT

CORNER, RES = (-52, -42), 80
STEP = .5                                       # between two stations, metres
ALONG = np.arange(-.4, .401, .025)
ASPHALT = ('segment', 'pad', 'intersection', 'roundabout', 'highway')
INSIDE, OUTSIDE, BAND = np.arange(.60, .91, .03), np.arange(-.45, -.14, .03), np.arange(.03, .43, .03)


def edges():
    """Lines between asphalt and gravel, and a test for asphalt."""
    s = np.load(ROOT/'work/site.npz')
    corners = s['xyz'][s['tri']][:, :, :2]
    names = s['names'].astype(str)
    group = {'gravel': ['gravel'], 'asphalt': [n for n in names if n.startswith(ASPHALT) and 'concrete' not in n]}
    area = {k: sh.union_all(sh.polygons(corners[np.isin(names[s['ids']], v)]), grid_size=.001) for k, v in group.items()}
    line = sh.line_merge(sh.intersection(area['gravel'].boundary, area['asphalt'].buffer(.004)))
    sh.prepare(area['asphalt'])
    return [p for p in sh.get_parts(line) if p.length > 1], area['asphalt']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('map', type=Path, help='overhead map of July, 80 pixels per metre, from (-52, -42)')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/edge_dust.json')
    opts = ap.parse_args()
    photo = np.load(opts.map, mmap_mode='r')
    lines, asphalt = edges()

    def tone(points):
        """Logarithm of the brightness; nan where the map has no picture."""
        pixel = (points-CORNER)*RES
        low = np.maximum(np.floor(pixel.reshape(-1, 2).min(0)).astype(int)-2, 0)
        high = np.ceil(pixel.reshape(-1, 2).max(0)).astype(int)+3
        part = np.ascontiguousarray(photo[low[1]:high[1], low[0]:high[0]]).astype('f')
        value = cv2.remap(part.mean(2), (pixel-low-.5).astype('f'), None, cv2.INTER_LINEAR)
        return np.where(value > 8, np.log(np.maximum(value, 1)), np.nan)
    runs, read, wrong = [], 0, 0
    for line in lines:
        run = []
        for s in np.arange(STEP/2, line.length, STEP):
            a, b = (np.array(line.interpolate(np.clip(s+d, 0, line.length)).coords[0]) for d in (-.15, .15))
            along = (b-a)/np.linalg.norm(b-a)
            inward = np.array([-along[1], along[0]])
            if not asphalt.contains(sh.Point((a+b)/2+inward*.2)):
                inward = -inward
            across = np.concatenate([OUTSIDE, BAND, INSIDE])
            p = (a+b)/2+across[:, None, None]*inward+ALONG[None, :, None]*along
            if not asphalt.contains(sh.Point((a+b)/2+inward*.9)):
                continue
            t = tone(p)
            if np.isnan(t).mean(1).max() > .5:                     # a gap in the map
                continue
            out, band, road = np.split(np.nanmedian(t, 1), [len(OUTSIDE), len(OUTSIDE)+len(BAND)])
            dark, light = np.median(road), np.median(out)
            if light-dark < .12 or np.ptp(road) > .25:             # shade, or stone hidden by grass: nothing to compare with
                continue
            share = np.clip((band-dark)/(light-dark), 0, 1)
            covered = share > .3
            if covered.all():                                       # no end within the strip: rather an edge drawn at the wrong place
                wrong += 1
                continue
            width = BAND[np.argmin(covered)-1]+.015 if covered[0] else 0.
            read += 1
            run.append([*((a+b)/2).round(2).tolist(), round(float(width), 3), round(float(share[:max(round(width/.03), 1)].mean()), 2)])
        if len(run) > 1:
            runs.append(run)
    rows = np.concatenate(runs)
    print(f'{sum(line.length for line in lines):.0f} m of edge, {read} stations read, {wrong} left out because the edge seems to lie elsewhere')
    print('Dust reaches %.2f m at the median, quartiles %.2f and %.2f m, 90 %%: %.2f m;' % tuple(np.percentile(rows[:, 2], [50, 25, 75, 90])),
          f'none at {np.mean(rows[:, 2] == 0):.0%}')
    about = ('Dust and loose stone on the asphalt beside gravel. Runs of [x, y, width in metres, strength 0 to 1], every 0.5 m. '
             'Written by scripts/measure/edge_dust.py from the July map.')
    text = json.dumps({'about': about, 'runs': runs})
    opts.output.write_text(text.replace('], [[', '],\n [[').replace('"runs": ', '\n"runs":\n '))


if __name__ == '__main__':
    main()
