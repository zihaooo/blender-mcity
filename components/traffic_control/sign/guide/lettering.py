"""Lettering of the street blades: Series C of the US highway alphabets, with its stroke of 14 % of the cap height."""
from math import cos, pi, sin
from components.traffic_control.sign.guide.overhead_lettering import STROKE, bar, shapes
from components.shared.panel.model import panel

STROKE['blade'] = (.14,.13)


def glyph(ch, w):
    """Outlines with holes of one letter of width w, in units of its height."""
    stem = STROKE['blade'][0]
    if ch in 'il':
        stem *= .95
        dot = [(w/2+.09*cos(i*pi/12),.905+.09*sin(i*pi/12)) for i in range(24)]
        upright = bar((w-stem)/2,0,(w+stem)/2,.75 if ch=='i' else 1)
        return [upright,(dot,[])] if ch=='i' else [upright]
    return shapes(ch,w,'blade')


def letters(o, x, z, base, height, row, side=1, rotation=None, label='street_name', place=lambda y,v: (y,v)):
    """Row of (character, centre, width) in metres. base is the height above the sign centre z, and place
    moves a point (right, up) of the sign face, for lettering that was not applied straight."""
    for ch,centre,width in row:
        # Strokes overlap, so each lies a hair above the one before.
        for k,(outer,holes) in enumerate(glyph(ch,width/height)):
            loops = [[place(centre-width/2+u*height,base+v*height) for u,v in loop] for loop in (outer,*holes)]
            panel(o,label,'white',x+.0004*k,z,loops[0],side,holes=loops[1:],rotation=rotation)
