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
            on, period = dash
            for s in np.arange(0, line.length-.15, period):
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

    north = curve(LAYOUT['north_centre'])
    for dx in (-.13, .13):
        # Offset normal to the curve so both stripes survive the 90° bend.
        maize.append(north.offset_curve(dx).buffer(.055,cap_style='flat'))
        stripe([(81.49+dx,266),(81.79+dx,300)], .11, maize)
    # S-iter paint maxima on the long test highway. Eastward drift is
    # 0.85 m per 100 m. White skip lines repeat about every 4.27 m.
    def highway_line(x60, start, end, **kwargs):
        stripe([(x60+.0085*(y-60),y) for y in (start,end)], **kwargs)

    highway_line(116.8, 33.54, 267.9, color=maize)
    stripe([(118.567,267.9),(118.70,281)])
    stripe([(109.88,33.54),(109.98,58),(110.30,93),(110.64,120),(110.89,150),
            (111.01,175),(111.42,226),(111.84,274),(112.05,281)],.13)
    for x60 in (113.14, 120.46):
        highway_line(x60, 33.52, 48, dash=(1.40, 4.267))
        highway_line(x60, 50.55, 248.22, dash=(1.45, 4.267))
    # The north gantry spans a change of paint phase. The west skips
    # continue well beyond the east fork. Both then become solid lines.
    stripe([(114.94,250.69),(114.98,276.31),(115.22,303.24)],dash=(1.32,4.267))
    stripe([(115.24,306.08),(115.27,308.24)],.128)
    stripe([(122.13,251.24),(122.25,270.16)],dash=(1.61,4.30))
    stripe([(122.26,272.39),(122.34,282.04)],dash=(1.34,4.17))
    highway_line(124.14, 33.57, 104.36)
    highway_line(124.14, 108.2, 178, dash=(1.45, 4.267))
    stripe([(125.15,178.3),(125.36,209),(125.52,219),(125.40,231),
            (125.71,250),(125.70,264),(125.68,278)],.13)
    # Approach stripes and pedestrian crossings, measured in rectified views.
    def bars(a, b, count, length, width=.30):
        step = np.subtract(b, a)
        axis = np.array([-step[1], step[0]]) * (.5*length/np.linalg.norm(step))
        for p in np.linspace(a, b, count):
            stripe([p-axis, p+axis], width)

    for region in ('pad','town'):
        table = MARKINGS[region]
        for row in table['crosswalks']:
            bars(*row)
        for key,colour in [('white',white),('yellow',maize)]:
            for width,points,*pattern in table.get(key,[]):
                stripe(points,width,colour,*pattern)
    # The outside lane of the eastern return follows the banked bend.
    stripe([(113.5,-14.1),(117,-15),(124.5,-11.3),(132.4,-2.5),(135,7),(134.6,20),
            (132.97,34.00),(132.20,40),(131.50,46),(130.54,55),(129.59,62)])
    stripe([(117,-20.6),(126,-16),(135.9,-6),(139.9,5),(139.37,18),
            (137.43,34.54),(136.76,40),(135.71,49),(134.6,58),(133.71,65),(131.58,83.6),(130.22,95.55),(129.75,99.47),(129.34,104.16),(129.28,105.88),(129.24,109)])
    stripe([(132.97,34.00),(137.43,34.54)],.60)
    stripe([(124.54,103.72),(124.97,100.39),(125.61,95.32),(126.85,84.91),(128.59,71.43),(129.56,62)])
    stripe([(125.17,178.32),(126.55,188.33),(128.12,193.52),(131.43,204.1)])
    stripe([(129.24,109),(129.7,146),(130.1,176.7)])
    # Two different hatch tools opposite the median. Clip each row
    # of parallel stripes at the measured boundary of the painted bay.
    for corners, x, y, pitch, slope, width, count in [
        ([(35.48,172.10),(39.84,172.08),(39.87,174.23),(35.48,174.52)],
         35.14,173.20,.802,1.09,.276,7),
        ([(33.43,155.02),(36.60,155.02),(39.45,157.98),(33.51,157.98)],
         33.40,157.08,1.16,1.03,.113,4)]:
        bay = sh.Polygon(corners)
        for i in range(count):
            p = x + i*pitch
            axis = sh.LineString([(p-4,y-4*slope),(p+4,y+4*slope)])
            white.append(axis.buffer(width/2).intersection(bay))
    stripe([(38.42,204.53),(41.48,198.64)],.35)
    for delta in (0,1.64):
        stripe([(36.61-delta,203.61-.45*delta),(39.31-delta,197.8-.45*delta)],.117,dash=(.66,1.13))
    stripe([(-18.57,197.91),(-15.24,197.94)],.58)
    stripe([(-15.28,178.24),(-15.19,182.79),(-15.12,190.8),(-14.99,195.8),(-14.58,199.4)],.102,maize)
    # The two sides of the boulevard crossing converge slightly on the island.
    for dx in (-.96,.96):
        stripe([(69.89+dx,166.98),(70.46+dx,175.31)],.095)
        stripe([(70.31+dx,153.24),(69.94+dx,161.83)],.097)
    for dx in (-.13,.13):
        stripe([(x+dx,y) for x,y in [(-26.865,-1.245),(-26.78,15),(-26.58,35),(-26.79,49.64),(-26.29,65),
               (-24.15,85),(-21.7,99)]],.108,maize)
        stripe([(x+dx,y) for x,y in [(-21.0,110),(-19.15,125),(-17.33,139),(-16.47,149)]],.10,maize)
    for x,y,dx,dy in [(-20.25,140.8,3.1,-.4),(-18.55,125.8,3.1,-.5),(-23.91,112.2,3,-.4)]:
        stripe([(x,y),(x+dx,y+dy)],.39)
    for dx in (-.126,.126):
        stripe([(81.43+dx,231),(81.49+dx,266)],.105,maize)
    # The northwest bend carries twin yellow lines to the stop approach.
    approach = curve([(41.7,247.46),(45.06,250.71),(48,253.52),(51,255.64),
                      (54,257.41),(58,258.93),(62,259.72),(66,260.03),(73.22,260.19)])
    for offset in (-.115,.115):
        maize.append(approach.offset_curve(offset).buffer(.05,cap_style='flat'))
    # Southern approach, measured centreline, buffer and stop for the refuge.
    for dx in (-.216,.216):
        stripe([(59.35+dx,48.52),(62.36+dx,50.73),(65.1+dx,52.5),(68.99+dx,54.71),(71.76+dx,57.04)],.104,maize)
        stripe([(59.25+dx,49.38),(61.3+dx,51.86),(64.2+dx,53.55),(67.81+dx,56.16),(70.63+dx,58.66)],.103,maize)
    for delta in (0,.32):
        stripe([(74.07+delta,63.79),(74.92+delta,65),(76.72+delta,69),(78.12+delta,75),
                (78.68+delta,83),(78.80+delta,92.96)],.104,maize)
    stripe([(57.8,55.43),(59.84,56.21),(61.28,56.99),(63.83,58.44),(66.23,60.15),(68.72,62.59)],.138)
    stripe([(70.25,63.94),(72.44,67),(74.52,73),(75.28,80.14),(75.46,92.58)],.13)
    stripe([(59.83,43.37),(65.1,46.96),(70.4,50.39),(77.25,55.9)],.14)
    stripe([(78.82,58.48),(79.68,59.72),(80.31,60.73),(81.35,62.54),(82.76,65.64),(84.55,73),(85.38,83),(85.56,94.12)],.14)
    # Foot crossing across both approaches to the refuge.
    for a,b in [((76.04,59.76),(74.89,58.34)),((76.88,59.09),(75.6,57.76)),
                ((77.89,58.47),(76.4,57.06)),((71.3,60.95),(72.58,62.34)),
                ((70.64,61.56),(71.9,62.9)),((69.87,62.14),(71.08,63.48))]:
        stripe([a,b],.085)
    # Double yellow through the bus bay street.
    for dy in (0,.255):
        stripe([(35.16,103.62+dy),(49.6,103.49+dy),(70.20,103.34+dy)],.105,maize)
        stripe([(88.6,260.22+dy),(99.51,260.25+dy)],.10,maize)
    stripe([(37.62,99.75),(59.77,99.58),(63.62,99.55)],.125)
    keep = layers['segment'].difference(sh.union_all([
        v for k,v in layers.items() if k.startswith('sidewalk') or k in ('curb','island')]))
    return dict(white=sh.union_all(white).intersection(keep),
                yellow=sh.union_all(maize).intersection(keep), logo=logo)
