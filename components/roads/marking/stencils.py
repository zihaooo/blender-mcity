"""Pavement legends in metres. Local +Y is the direction of travel.

The 8 ft word height and nominal arrow lengths are standard starting
dimensions. Letter spacing, stencil breaks, arrow wings, and the two
different turn tools are measured from the rectified Mcity paint.
"""
from functools import lru_cache

import numpy as np
import shapely as sh
from shapely.affinity import affine_transform, translate

from components.roads.surface.layout import perimeter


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
    return translate(full.difference(sh.union_all(cuts)), -full.bounds[2]/2, -1.2192)


def through(length, axis=0):
    h = length/2
    return translate(sh.Polygon([(-.152,-h),(.152,-h),(.152,h-1.42),
                      (.55,h-1.524),(0,h),(-.55,h-1.524),(-.152,h-1.42)]),axis)


def turn(kind):
    # Straight shaft, tangent quarter bend and a separate, notched head.
    # The pad uses a broad head with a longer spur than the town arrows.
    compound = kind == 'combined'
    broad = compound or kind == 'right'
    x, y = (.60,-1.33) if compound else (.78,-.235)
    r = .89
    theta = np.linspace(0,np.pi/2,19)
    unit = np.c_[np.cos(theta),np.sin(theta)]
    start = [x-r,y]
    top = y+r
    arc = sh.Polygon(np.vstack([start+unit*[r+.152,r+.242],
                                start+unit[::-1]*[r-.152,r-.242]]))
    base = x - (1.045 if broad else 1.12)
    wing = base + (.17 if broad else .066)
    w = .90 if broad else .626
    tip = x - (1.84 if broad else 1.716)
    head = sh.Polygon([(x-r+.02,top-.242),(base,top-.242),(wing,top-w),
                       (tip,top),(wing,top+w),(base,top+.242),(x-r+.02,top+.242)])
    if compound:
        stem = through(3.90,x)
    else:
        stem = sh.box(x-.152,-1.02,x+.152,y+.005)
    tool = sh.union_all([arc,stem,head]).simplify(.0001)
    if broad and not compound:
        tool = translate(tool,0,-.36)
    if kind.startswith('right'):
        tool = affine_transform(tool,[-1,0,0,1,0,0])
    return tool


def railway():
    # Bars have flat ends across the lane. Both R's face approaching traffic.
    def crossing(sign):
        a,b = sign*.998,sign*1.018
        return sh.Polygon([(a-.186,-3.015),(a+.186,-3.015),(-b+.186,3.015),(-b-.186,3.015)])

    bowl = perimeter([[-.14,-.87],[-.14,.87],[.012,.87],[.14,.87,.14,.403],
                      [.14,.107,.033,-.016],[.15,-.87],[.066,-.87],[-.04,-.081],
                      [-.065,-.081],[-.065,-.87]])
    hole = perimeter([[-.065,.66],[-.004,.66],[.065,.66,.065,.403],
                      [.065,.125,-.004,.125],[-.065,.125]])
    r = bowl.difference(hole)
    return sh.union_all([crossing(-1),crossing(1),translate(r,-1.03),translate(r,1.03)])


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


def stencil(kind):
    if kind == 'target':
        return target()
    if kind == 'ONLY_narrow':
        return affine_transform(word('ONLY'),[.80,0,0,1,0,0])
    if kind in ('ONLY','YIELD'):
        return word(kind)
    if kind == 'through':
        return through(2.90)
    if kind in ('left','right','right_town','combined'):
        return turn(kind)
    if kind == 'rail':
        return railway()
    if kind == 'accessible':
        return accessible()
    raise ValueError(kind)


def place(kind, x, y, bearing):
    angle = np.radians(bearing)
    c,s = np.cos(angle),np.sin(angle)
    return affine_transform(stencil(kind),[c,s,-s,c,x,y])
