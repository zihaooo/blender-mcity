"""Ink geometry in fractions of the measured full diagonal of a roll-up sign."""
from math import cos, pi, sin
from components.traffic_signs.panel.model import panel, disc
from components.traffic_signs.panel.alphabet import legend


def flagger(o,x,z,d):
    # W20-7 with raised hand and octagonal paddle (g02599, g00425).
    def ink(name,points):
        panel(o,name,'sign_ink',x,z,[(u*d,v*d) for u,v in points])
    ink('paddle',[(-.133+.084*cos((i+.5)*pi/4),.178+.084*sin((i+.5)*pi/4))
                  for i in range(8)])
    ink('handle',[(-.14,-.301),(-.126,-.301),(-.126,.100),(-.14,.100)])
    disc(o,x,.089*d,z+.14*d,.05*d,'sign_ink')
    ink('flagger',[(-.126,.065),(.078,.069),(.232,.048),(.241,.103),(.273,.099),
                   (.253,.009),(.147,.019),(.147,-.088),(.151,-.293),
                   (.115,-.293),(.088,-.142),(.068,-.293),(.029,-.293),
                   (.037,-.081),(.037,.016),(-.126,.037)])


def shift(o,x,z,d):
    # Tangent-continuous reverse curve with a flat tail and swept arrow barbs.
    def cubic(a,b,c,e):
        result = []
        for i in range(1,17):
            t = i/16
            s = 1-t
            result.append(tuple(s**3*u+3*t*s*s*v+3*t*t*s*w+t**3*h
                                for u,v,w,h in zip(a,b,c,e)))
        return result
    outline = [(-.197,-.248),(-.197,-.188)]
    outline += cubic(outline[-1],(-.197,-.011),(.041,-.025),(.041,.105))
    outline += [(.041,.14),(-.026,.122),(-.04,.127),(-.04,.14),(.086,.332),
                (.212,.14),(.212,.127),(.198,.122),(.131,.14),(.131,.105)]
    outline += cubic(outline[-1],(.131,-.077),(-.102,-.07),(-.102,-.188))
    outline.append((-.102,-.248))
    panel(o,'reverse_curve','sign_ink',x,z,[(a*d,b*d) for a,b in outline])


def merge(o,x,z,d):
    def ink(label,points):
        panel(o,label,'sign_ink',x,z,[(a*d,b*d) for a,b in points])
    ink('lane',[(-.151,-.28),(-.074,-.28),(-.074,.28),(-.151,.28)])
    # The right edge transitions inward above the last of three broken stripes.
    edge = [(.148,-.28)]
    for j in range(25):
        t = j/24
        edge.append((.148-.068*t*t*(3-2*t),-.095+.29*t))
    edge.append((.080,.28))
    ink('taper',edge+[(a-.075,b) for a,b in reversed(edge)])
    for j in range(3):
        lo = -.28+j*.088
        ink('dash',[(.007,lo),(.029,lo),(.029,lo+.051),(.007,lo+.051)])


def instruction(o,x,z,d,kind,offset):
    y,dz = offset
    if kind=='work':
        rows = [('ROAD',.181,.351),('WORK',0,.358),('AHEAD',-.179,.426)]
        h = .109
    elif kind=='closed':
        rows = [('RIGHT LANE',.08,.582),('CLOSED',-.069,.361),('AHEAD',-.218,.312)]
        h = .093
    else:
        return {'flagger':flagger,'shift':shift,'merge':merge}[kind](o,x,z+dz,d)
    for word,level,w in rows:
        legend(o,word,x,z+dz+level*d,h*d,'sign_ink',width=w*d,y=y)
