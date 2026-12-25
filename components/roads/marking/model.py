"""Roads / marking. Dimensions in metres."""
import json
import numpy as np
import shapely as sh
from components.roads.surface.layout import curve, LAYOUT
from components.roads.marking.stencils import place
from mcity import ROOT

MARKINGS = json.loads((ROOT/'layout/markings.json').read_text())


def paint(layers):
    white, maize = [], []
    def stripe(coords, width=.13, color=white, dash=None):
        line = curve(coords)
        if dash:
            from shapely.ops import substring
            # Either a regular period or the measured start of every dash.
            on, period = dash
            for s in period if np.ndim(period) else np.arange(0, line.length-.15, period):
                color.append(substring(line, s, min(s+on, line.length)).buffer(width/2, cap_style='flat'))
        else:
            color.append(line.buffer(width/2, cap_style='flat'))

    # The outer lane opens onto three approaches. The perimeter between
    # the gores is not concentric with the inner lanes.
    rings = LAYOUT['rings']
    def arc(radius, start, end, width, colour, centre=rings['centre']):
        t = np.radians(np.linspace(start,end,max(5,1+int((end-start)/.64))))
        xy = centre + radius*np.c_[np.cos(t),np.sin(t)]
        colour.append(sh.LineString(xy).buffer(width/2, cap_style='flat'))

    inner, skip, centreline, divider, outer = rings['radii']
    arc(inner,0,360,.30,white)
    arc(centreline,0,360,.13,maize)
    for radius, count, phase, span, width in [
            (skip,25,4.65,7.3,.296), (divider,28,-2.1,8.85,.115)]:
        for angle in phase + np.arange(count)*360/count:
            arc(radius,angle,angle+span,width,white)
    for start,end in [(78.85,104.8),(158.8,215.5),(256.1,301.65),(321.9,401.9)]:
        arc(outer,start,end,.129,white,rings['outer_centre'])
    white.extend(place(*row) for row in MARKINGS['stencils'])

    # Measured outline of the symmetrical block M within the blue disk.
    half = [(-9.45,6.83),(-3.85,6.83),(0,1.3),(0,-4.48),(-3.55,.2),
            (-3.55,-2.7),(-2.2,-2.7),(-2.2,-6.83),(-9.45,-6.83),
            (-9.45,-2.7),(-8,-2.7),(-8,2.7),(-9.45,2.7)]
    centre = LAYOUT['roundabouts']['south']['centre']
    left = sh.Polygon(centre + np.array(half))
    right = sh.Polygon(centre + np.array(half)*[-1,1])
    logo = left.union(right)

    # Bars are square to the row unless their own direction is given,
    # in degrees from +X. Some rows cross the road at a slant.
    for a, b, count, length, width, *turn in MARKINGS['crosswalks']:
        step = np.subtract(b, a)
        angle = np.radians(turn[0]) if turn else np.arctan2(step[0], -step[1])
        axis = .5*length*np.array([np.cos(angle), np.sin(angle)])
        for p in np.linspace(a, b, count):
            stripe([p-axis, p+axis], width)
    # Light blue: the two lines of the accessible stall and its symbol.
    blue = [place(*row) for row in MARKINGS['blue_stencils']]
    for colour, name in ((white, 'white'), (maize, 'yellow'), (blue, 'blue')):
        for width, points, *pattern in MARKINGS[name]:
            stripe(points, width, colour, *pattern)
    # Hatched bays: parallel bars clipped at the outline of the bay.
    for corners, start, pitch, slope, width, count, *colour in MARKINGS['hatches']:
        bay = sh.Polygon(corners)
        for i in range(count):
            x, y = start[0] + i*pitch, start[1]
            axis = sh.LineString([(x-4,y-4*slope),(x+4,y+4*slope)])
            (maize if colour == ['yellow'] else white).append(axis.buffer(width/2).intersection(bay))
    keep = layers['segment'].difference(sh.union_all([
        v for k,v in layers.items() if k.startswith('sidewalk') or k in ('curb','island')]))
    white = sh.union_all(white).intersection(keep)
    return dict(white=white, yellow=sh.union_all(maize).intersection(keep), logo=logo,
                blue_paint=sh.union_all(blue).intersection(keep).difference(white))
