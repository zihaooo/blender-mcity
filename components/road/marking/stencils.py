"""Pavement legends in metres. Local +Y is the direction of travel.

The 8 ft word height and nominal arrow lengths are standard starting
dimensions. Letter spacing, stencil breaks, arrow wings, and the two
different turn tools are measured from the rectified Mcity paint.
"""
from functools import lru_cache

import numpy as np
import shapely as sh
from shapely.affinity import affine_transform, rotate, scale, translate

from components.road.surface.layout import perimeter


def letters():
    # Baseline y=0. Counters are holes in the road paint itself.
    h = 2.4384
    y = sh.Polygon([(0,h),(.113,h),(.241,1.596),(.37,h),(.483,h),
                    (.296,1.216),(.296,0),(.187,0),(.187,1.216)])
    e = sh.Polygon([(0,0),(.397,0),(.397,.385),(.109,.385),(.109,1.03),
                    (.318,1.03),(.318,1.41),(.109,1.41),(.109,h-.385),
                    (.397,h-.385),(.397,h),(0,h)])
    l = sh.Polygon([(0,0),(.392,0),(.392,.385),(.11,.385),(.11,h),(0,h)])
    d = perimeter([[0,0],[.16,0],[.337,0,.428,.19,.428,.53],
                   [.428,h-.53],[.428,h-.19,.337,h,.16,h],[0,h]])
    d = d.difference(perimeter([[.107,.385],[.169,.385],[.32,.385,.32,.682],
                                 [.32,h-.682],[.32,h-.385,.169,h-.385],[.107,h-.385]]))
    n = sh.Polygon([(0,0),(.104,0),(.104,1.52),(.34,0),(.441,0),(.441,h),
                    (.337,h),(.337,.94),(.104,h),(0,h)])

    def oval(x, y, rx, ry):
        return perimeter([[x-rx,y],[x-rx,y-ry*1.35,x+rx,y-ry*1.35,x+rx,y],
                          [x+rx,h-y],[x+rx,h-y+ry*1.35,x-rx,h-y+ry*1.35,x-rx,h-y]])

    o = oval(.212,.47,.212,.46).difference(oval(.212,.62,.105,.235))
    return dict(Y=y,I=sh.box(0,0,.105,h),E=e,L=l,D=d,N=n,O=o)


def word(text):
    glyphs = letters()
    offsets = {'YIELD': [0,.586,.79,1.287,1.791], 'ONLY': [0,.609,1.25,1.694]}
    full = sh.union_all([translate(glyphs[c],x) for c,x in zip(text,offsets[text],strict=True)])
    # The field stencils are assembled from four strips.
    cuts = [sh.box(-.1,y-.014,2.4,y+.014) for y in (.608,1.218,1.827)]
    middle = translate(full.difference(sh.union_all(cuts)), -full.bounds[2]/2, -1.2192)
    # Six words YIELD and two words ONLY are 1.1 % (0.6 to 1.9) shorter than 8 ft, the same in both drives. ONLY is 1.8 % narrower than these offsets.
    return scale(middle, .982 if text == 'ONLY' else 1, .989, origin=(0, 0))


def through(length, axis=0, head=1.42, wide=.55):
    h = length/2
    return translate(sh.Polygon([(-.152,-h),(.152,-h),(.152,h-head),
                      (wide,h-head-.104),(0,h),(-wide,h-head-.104),(-.152,h-head)]),axis)


# The heads of the turn arrows are stencils of their own. The crew laid them by hand, so they sit a little askew on the shaft.
# Read on the overhead maps of both drives: tip (x, y), half width, length from tip to wings, notch in the base, turn in degrees.
HEADS = dict(left=(-.92, .673, .91, .865, .10, -8.), right_town=(-.92, .689, .71, .675, .08, -8.), left_long=(-.925, .66, .72, .89, .02, -1.),
             right=(-.99, .352, .91, .865, .245, -11.), combined=(-1.115, -.331, .855, .83, .16, -4.6),
             combined_town=(-1.145, -.50, .855, .83, .16, -3.7))
SHAFTS = dict(right=(.78, -.595), combined=(.60, -1.226), combined_town=(.60, -1.346))      # start of the bend: x of the shaft, y; all others (.78, -.235)


def turn(kind):
    """Arrow to the left with a tangent quarter bend. Right turns are its mirror image."""
    x, y = SHAFTS.get(kind, (.78, -.235))
    r = .89
    theta = np.linspace(0,np.pi/2,19)
    unit = np.c_[np.cos(theta),np.sin(theta)]
    start = [x-r,y]
    arc = sh.Polygon(np.vstack([start+unit*[r+.152,r+.242],
                                start+unit[::-1]*[r-.152,r-.242]]))
    if kind == 'combined':
        stem = through(3.90,x)
    elif kind == 'combined_town':       # a shorter head on a longer shaft
        stem = translate(through(4.08,x,1.32,.53),0,.09)
    else:
        stem = sh.box(x-.152,y-.785,x+.152,y+.005)
    tip, across, wide, length, notch, askew = HEADS[kind]
    head = sh.Polygon([(0,0),(length,wide),(length-notch,0),(length,-wide)])
    head = translate(rotate(head,askew,origin=(.6*length,0)),tip,across)
    base = translate(rotate(sh.Point(length-notch,0),askew,origin=(.6*length,0)),tip,across)
    neck = sh.Polygon([(x-r+.02,y+r-.242),(x-r+.02,y+r+.242),(base.x-.05,base.y+.242),(base.x-.05,base.y-.242)])
    tool = sh.union_all([arc,stem,neck,head]).simplify(.0001)
    return scale(tool,-1,1,origin=(0,0)) if kind.startswith('right') else tool


# Arrows measured one by one, on seven July photos laid flat on the road: the two wings differ, and the bend is wider than the shaft.
# tip (x, y), half width of the head on both sides, length from tip to wings, how far each wing stands behind the base; half width of the
# shaft (inner, outer side) and of the bend at the head; the shaft below the start of the bend at (.78, -.235).
MEASURED = dict(left_west_street=dict(tip=(-.925, .66), wings=(.774, .696), length=.88, back=(.023, -.010), shaft=(.158, .155), bend=(.278, .230), end=.747))


def measured(kind):
    m = MEASURED[kind]
    x, y, r = .78, -.235, .89
    (inner, outer), (thin, thick), (left, up), base = m['shaft'], m['bend'], m['tip'], m['tip'][0]+m['length']
    theta = np.linspace(0, np.pi/2, 19)
    unit, start = np.c_[np.cos(theta), np.sin(theta)], [x-r, y]
    arc = sh.Polygon(np.vstack([start+unit*[r+outer, r+thick], start+unit[::-1]*[r-inner, r-thin]]))
    stem = sh.box(x-inner, y-m['end'], x+outer, y+.005)
    head = sh.Polygon([(left, up), (base+m['back'][0], up+m['wings'][0]), (base, up), (base+m['back'][1], up-m['wings'][1])])
    neck = sh.Polygon([(x-r+.02, y+r-thin), (x-r+.02, y+r+thick), (base-.05, y+r+thick), (base-.05, y+r-thin)])
    return sh.union_all([arc, stem, neck, head]).simplify(.0001)


def railway(ahead=0., bars=((0, 0), (0, 0)), ends=((-3.015, 3.015), (-3.015, 3.015))):
    # Bars have flat ends across the lane. Both R's face approaching traffic. ahead: how far they stand in front of the middle.
    # bars: how far the two bars lie beside their usual place, x and y; ends: where they begin and stop along the lane.
    def crossing(sign,near,far):
        a,b = (sign*(.998-2.016*(y+3.015)/6.03) for y in (near,far))
        return sh.Polygon([(a-.186,near),(a+.186,near),(b+.186,far),(b-.186,far)])

    bowl = perimeter([[-.14,-.87],[-.14,.87],[.012,.87],[.14,.87,.14,.403],
                      [.14,.107,.033,-.016],[.15,-.87],[.066,-.87],[-.04,-.081],
                      [-.065,-.081],[-.065,-.87]])
    hole = perimeter([[-.065,.66],[-.004,.66],[.065,.66,.065,.403],
                      [.065,.125,-.004,.125],[-.065,.125]])
    r = bowl.difference(hole)
    return sh.union_all([translate(crossing(-1,*ends[0]),*bars[0]),translate(crossing(1,*ends[1]),*bars[1]),translate(r,-1.03,ahead),translate(r,1.03,ahead)])


def target():
    """Four capped spokes around an open hub, witness bar and split square."""
    origin = sh.Point(0,0)
    hub = origin.buffer(.61).difference(origin.buffer(.305))
    arm = sh.union_all([sh.box(-.152,.53,.152,1.37), sh.box(-.762,1.22,.762,1.524)])
    square = sh.box(-1.524,2.08,1.524,5.128)
    cells = [sh.box(a,2.215,b,4.993) for a,b in ((-1.389,-.067),(.067,1.389))]
    pieces = [hub, square.difference(sh.union_all(cells)), sh.box(1.83,-1.524,2.44,1.524)]
    for c,s in ((1,0),(0,1),(-1,0),(0,-1)):
        pieces.append(affine_transform(arm,[c,s,-s,c,0,0]))
    return sh.union_all(pieces)


@lru_cache(None)
def accessible():
    """Wheelchair symbol, traced from the July orthophoto; origin at the wheel centre."""
    t = np.radians(np.linspace(213, 414, 24))
    wheel = sh.LineString(.288*np.c_[np.sin(t), -np.cos(t)])
    body = sh.LineString([(-.085,.55), (-.065,.29)]).buffer(.036, cap_style='flat')
    parts = [wheel.buffer(.026, cap_style='flat'), sh.Point(-.08,.60).buffer(.078), body]
    for points, width in [([(-.065,.29), (.185,.29)], .036), ([(-.055,.163), (.245,.163), (.345,-.145), (.49,-.152)], .05)]:
        parts.append(sh.LineString(points).buffer(width/2, cap_style='flat', join_style='mitre'))
    return sh.union_all(parts)


@lru_cache(None)
def cyclist():
    """What is left of a bicycle symbol in the lane at (15.35, 120.2): wheel, frame and rider, traced from five July photos."""
    t = np.radians(np.linspace(0, 360, 49))
    parts = [sh.LineString(np.c_[-.238+.143*np.cos(t)+.05*np.sin(t), .415+.39*np.sin(t)]).buffer(.03)]
    for points, width in [([(.126, .606), (-.008, .242), (-.092, .076)], .085),
                                 ([(-.014, .173), (-.062, -.106), (-.05, -.318), (.017, -.591)], .15),
                                 ([(-.014, -.591), (.095, -.964)], .045),
                                 ([(.089, -.903), (.102, -1.009)], .085),
                                 ([(.117, .158), (.171, -.121)], .085),
                                 ([(.32, .339), (.423, .121)], .09),
                                 ([(.335, .764), (.265, .576), (.317, .409)], .045),
                                 ([(.486, .939), (.544, .748)], .055),
                                 ([(.223, -.212), (.238, -.297)], .06)]:
        parts.append(sh.LineString(points).buffer(width/2, cap_style='flat', join_style='mitre'))
    return sh.union_all(parts)


def stencil(kind):
    if kind == 'target':
        return target()
    if kind == 'ONLY_narrow':
        return affine_transform(word('ONLY'),[.815,0,0,1,0,0])
    if kind in ('ONLY','YIELD'):
        return word(kind)
    if kind == 'through':
        return through(2.90)
    if kind in ('left','left_long','right','right_town','combined','combined_town'):
        return turn(kind)
    if kind in MEASURED:
        return measured(kind)
    if kind == 'rail':
        return railway()
    if kind == 'rail_ahead':
        return railway(.28, ((.037, -.013), (-.014, -.005)), ((-2.93, 2.97), (-3.115, 2.985)))      # laid by hand; July photos
    if kind == 'accessible':
        return accessible()
    if kind == 'cyclist':
        return cyclist()
    raise ValueError(kind)


def place(kind, x, y, bearing):
    angle = np.radians(bearing)
    c,s = np.cos(angle),np.sin(angle)
    return affine_transform(stencil(kind),[c,s,-s,c,x,y])
