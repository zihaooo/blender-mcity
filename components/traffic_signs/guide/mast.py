"""Street names on signal poles and mast arms, and the boxes and cables strapped to a signal pole.

mast_blades in site.json has one row per sign: support, then for a pole the compass bearing in which the
blade stands out, for a mast arm the distance along the arm; MAP z of the centre, rise per metre towards
the outer end, and the words. A sign on an arm adds the gap between the arm and the sheet.
"""
import json
from math import atan
from mcity.blender.parts import Instance, Matrix, Vector, cos, direction, np, pi, placements, sin, site
from components.traffic_signs.guide.model import HEIGHT, LAYOUT, inscription
from components.traffic_signs.overhead.lettering import letters
from components.traffic_signs.panel.model import INK, panel, rectangle

PATH = 'traffic_control/sign/guide'
# Lettering of the larger signs, read from photographs resampled onto the plane of each sign.
LAYOUT.update({
    'Main St/30': (.762,.135,[('Main',(-.180,.104),(-.076,.076),(-.007,.026),(.062,.080)),('St',(.178,.042),(.216,.024))]),
    'Wolverine Ave/48': (1.219,.131,[('Wolverine',(-.407,.112),(-.300,.082),(-.231,.024),(-.160,.086),(-.066,.078),(.014,.054),
        (.070,.026),(.137,.080),(.228,.078)),('Ave',(.350,.050),(.403,.040),(.447,.038))]),
})
BLADES = {'Main St':'Main St/30','Wolverine Ave':'Wolverine Ave/48'}
SHEET = 1.219,.4064           # 48 x 16 in
ARM_WORDS = {
    'State': [(-.031,.104),(.065,.064),(.155,.096),(.245,.064),(.336,.098)],
    'Main': [(.009,.132),(.135,.100),(.223,.036),(.302,.098)],
}


def shaft(h, z):
    """Radius of a galvanised signal pole of height h at height z, as in pole() of the signal poles."""
    return .163-.068*z/h


def tilt(rise):
    """Turn about the facing axis that lifts the left end of a sign."""
    return Matrix.Rotation(-atan(rise),3,'X')


def pole_blade(p, h, bearing, z, rise, words):
    """Extruded blade on a cantilever arm that two straps hold to the pole. Local +Y points to the pole."""
    key = BLADES[words]
    w = LAYOUT[key][0]
    r = shaft(h,z-p.z)
    a = direction(bearing)
    reach = r+.014+w/2
    o = Instance('mast_blade',(p.x+cos(a)*reach,p.y+sin(a)*reach,z),a+pi/2)
    rot = tilt(rise)
    end, low = w/2, -HEIGHT/2
    o.box('blade','street_green',(0,0,0),(.011,w,HEIGHT),rot)
    for s in (-1,1):
        o.box('hem','street_green',rot @ Vector((0,0,s*(HEIGHT/2-.005))),(.018,w,.0104),rot)
        inscription(o,.0055,0,key,s,rot)
    # Tapered arm below the blade. Its lips grip the lower hem at three clips.
    x, tip = .011, end-.603
    root = end+.002
    outline = [(tip,low-.014),(root,low-.029),(root,low+.001),(tip,low+.001)]
    v = [rot @ Vector((s*x,y,q)) for s in (-1,1) for y,q in outline]
    o.add('arm','aluminium',v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],PATH)
    for d in (.018,.300,.585):
        for s in (-1,1):
            o.box('clip','aluminium',rot @ Vector((s*.0125,end-d,low+.013)),(.007,.034,.030),rot)
            c = rot @ Vector((s*.016,end-d,low+.017))
            o.rod('screw','zinc',c,c+Vector((s*.004,0,0)),.006,n=8)
    # Back plate against the pole, with a catch on the end of the blade.
    o.box('back_plate','aluminium',(0,end+.008,-.055),(.05,.016,.23))
    for s in (-1,1):
        o.box('catch','aluminium',(s*.0085,end-.008,-.006),(.006,.034,.03))
    axis = end+.014+r
    for q in (.042,-.136):
        k = shaft(h,z-p.z+q)
        o.post('strap','aluminium',0,axis,q-.008,q+.008,k+.003,n=32)
        o.box('buckle','zinc',(.034,axis-(k**2-.034**2)**.5-.004,q),(.022,.014,.024))
    o.finish()


def badge(o, x, rot):
    """Printed block M over the word city and a line of small type."""
    y = -.443
    panel(o,'badge','navy',x,0,[(y-.130,-.168),(y+.130,-.168),(y+.130,.166),(y-.130,.166)],rotation=rot)
    half = [(0,.015),(-.033,.065),(-.09,.065),(-.09,.037),(-.074,.037),(-.074,-.037),(-.09,-.037),(-.09,-.065),
            (-.022,-.065),(-.022,-.037),(-.038,-.037),(-.038,.012),(0,-.040)]
    outline = half+[(-u,v) for u,v in half[-2:0:-1]]
    x += INK
    panel(o,'block_m','logo',x,0,[(y+u,.090+v) for u,v in outline],rotation=rot)
    letters(o,x,-.095,.088,[('c',-.508,.050),('i',-.466,.013),('t',-.435,.038),('y',-.386,.064)],
            series='C',label='city',rotation=rot)
    # The type below is too small to read in any photo.
    panel(o,'small_type','trim',x,0,[(y-.115,-.1455),(y+.115,-.1455),(y+.115,-.1415),(y-.115,-.1415)],rotation=rot)


def arm_sign(k, along, z, rise, words, gap):
    """Flat sheet in front of a mast arm, on two banded brackets. Local +Y points to the pole."""
    supports = json.loads((placements/'signal_supports.json').read_text())
    row = supports['mast_arms'][k]
    root = Vector((*supports['posts'][k],row['root_z']))
    run = Vector(row['tip'])-root
    axis, reach = run.normalized(), run.length
    level = Vector((axis.x,axis.y,0)).normalized()
    side = Vector((-level.y,level.x,0))
    thick = lambda d: .096-.05*d/reach        # radius of the arm, as in mast_arm() of the signal poles
    seat = thick(along-SHEET[0]/2)+gap       # from the axis of the arm to the back of the sheet
    centre = root+axis*(along/axis.dot(level))
    o = Instance('arm_sign',(*(centre+side*seat).xy,z),np.arctan2(side.y,side.x))
    rot = tilt(rise)
    outline = rectangle(*SHEET,.02)
    panel(o,'reverse','aluminium',0,0,outline,1,.0025,rotation=rot)
    panel(o,'face','street_green',.0025,0,outline,1,rotation=rot)
    x = .0025+INK
    letters(o,x,-.088,.185,[(ch,c,w) for ch,(c,w) in zip(words,ARM_WORDS[words])],series='C',label='street_name',rotation=rot)
    badge(o,x,rot)
    for y in (.47,-.42):
        d = along-y
        c = o.local(root+axis*(d/axis.dot(level)))
        n = o.local(root+axis*((d+.01)/axis.dot(level)))-c
        k = thick(d)
        o.rod('band','aluminium',c-n*.8,c+n*.8,k+.003,n=28,path=PATH)
        o.box('bracket','aluminium',(-(seat-k)/2,y,c.z),(seat-k+.004,.05,.10),path=PATH)
        o.rod('bolt','zinc',(x-.001,y,c.z),(x+.005,y,c.z),.008,.006,n=12,path=PATH)
    o.finish()


def mast_signs(k, p, h):
    """All signs on support k, whose foot is at p and whose top is h above it."""
    for post,where,*rest in site['mast_blades']:
        if post==k:
            arm_sign(k,where,*rest) if k.startswith('mast_') else pole_blade(p,h,where,*rest)
