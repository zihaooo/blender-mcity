"""Backgrounds / lamps and utility poles behind the north fence, and two far masts. Dimensions in metres.

They stand 10 to 800 m beyond the fence, so only place, outline, height and colour follow the photos. Numbers: layout/placements/far_posts.json."""
import json

from mcity.blender.parts import Instance, Matrix, Vector, cos, direction, np, pi, placements, sin

DEEP = .6           # feet reach this far into the ground
HEIGHT = 7.6        # lamps of the parking lot above their ground


def lamp(x, y, top, heads):
    """Round steel post with flat drooping heads close to it."""
    foot = top-HEIGHT-DEEP
    o = Instance('far_lamp',(x,y,foot))
    h = top-foot
    o.post('shaft','aluminium',0,0,0,h-.03,.09,.06,16)
    o.post('collar','aluminium',0,0,0,DEEP+.12,.17,n=16)
    for bearing in heads:
        turn = Matrix.Rotation(direction(bearing),3,'Z')
        o.rod('arm','aluminium',(0,0,h-.09),turn @ Vector((.36,0,h-.05)),.032,n=10,path='lighting/arm')
        # The head falls slightly to its tip and tapers there.
        near,far = (.3,.13,.17),(.98,.07,.11)        # distance, thickness, half width
        points = [turn @ Vector((d,s*w,h-(d-.3)*.09-t*k)) for d,t,w in (near,far) for s,k in ((-1,0),(1,0),(1,1),(-1,1))]
        o.add('head','trim',points,[(0,1,2,3),(7,6,5,4),*((i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4))],'lighting/luminaire')
        a,b = Vector((.42,0,h-.155)),Vector((.9,0,h-.14))
        o.beam('lens','slate',turn @ a,turn @ b,.2,.02,path='lighting/luminaire')
    o.finish()


def arm_ends(row):
    """Three wire holders on the upper arm: both ends and the pole."""
    z,length = row['arms'][0][:2]
    way = Matrix.Rotation(direction(row['facing']),3,'Z') @ Vector((1,0,0))
    return [Vector((*row['at'],z+.16))+way*s*(length/2-.08) for s in (-1,0,1)]


def sagging(a, b, sag, n=12):
    return [a.lerp(b,t)-Vector((0,0,4*sag*t*(1-t))) for t in np.linspace(0,1,n+1)]


def poles(plan):
    for k,row in enumerate(plan['poles']):
        x,y,z = row['foot']
        o = Instance('far_pole',(x,y,z-DEEP))
        at = lambda p: Vector(p)-o.start
        foot,head = Vector((0,0,0)),at((*row['at'],row['top']))
        o.rod('shaft','deck_board',foot,head,*row['radius'],16)
        way = Matrix.Rotation(direction(row['facing']),3,'Z') @ Vector((1,0,0))
        for level,length,thick,braced in row['arms']:
            middle = at((*row['at'],level))
            o.beam('arm','wood',middle-way*length/2,middle+way*length/2,.12 if thick < .15 else .26,thick)
            for s in (-1,0,1):
                p = middle+way*s*(length/2-.08)
                o.rod('insulator','slate',p,p+Vector((0,0,.17)),.04,n=8)
            if braced:
                for s in (-1,1):
                    o.beam('brace','wood',middle+way*s*length*.3,middle-Vector((0,0,.75)),.04)
        if 'can' in row:
            a,b,low,high = row['can']
            p = at((row['at'][0]+a,row['at'][1]+b,low))
            o.post('can','trim',p.x,p.y,p.z,p.z+high-low,.2,n=20)
        if 'guard' in row:
            a,b,low,high = row['guard']
            lean = (head-foot)/head.z
            low,high = (Vector((a,b,0))+lean*(v-o.start.z) for v in (low,high))
            o.rod('guard','trim',low,high,.08,n=10)
        for i,j,sag in plan['wires']:
            if i == k:
                for p,q in zip(arm_ends(row),arm_ends(plan['poles'][j]),strict=True):
                    o.tube('wire','wire',[at(v) for v in sagging(p,q,sag)],.014,6)
        if k == len(plan['poles'])-1:
            line = plan['line']
            for side in (-.5,.5):
                shift = Vector((0,side*line['gap'],0))
                pts = [Vector(p)+shift for p in line['points']]
                for p,q in zip(pts,pts[1:]):
                    o.tube('wire','wire',[at(v) for v in sagging(p,q,line['sag'])],.014,6)
        o.finish()


def lattice(x, y, foot, top, side, ring, radius):
    """Three legs with zigzag bracing, and the ring of antennas below the top."""
    o = Instance('radio_mast',(x,y,foot))
    r = side/3**.5
    leg = [Vector((r*cos(a),r*sin(a),0)) for a in (pi/2,pi*7/6,pi*11/6)]
    high = Vector((0,0,top-foot-4))
    for p in leg:
        o.rod('leg','metal',p,p+high,.05,n=6)
    step = 1.6
    for k in range(int(high.z/step)):
        for i in range(3):
            a,b = leg[i],leg[(i+1)%3]
            a,b = (a,b) if k%2 else (b,a)
            o.beam('brace','metal',a+Vector((0,0,k*step)),b+Vector((0,0,(k+1)*step)),.04)
    o.post('tip','metal',0,0,high.z,top-foot,.05,n=8)
    for a in np.arange(3)*2*pi/3+.5:
        p = Vector((radius*cos(a),radius*sin(a),ring-foot))
        o.rod('mount','metal',(0,0,p.z),p,.05,n=6)
        o.post('antenna','trim',p.x,p.y,p.z-.7,p.z+1.1,.09,n=8)
    o.finish()


def tube(plan):
    """Steel tube with two rings of panel antennas."""
    foot = plan['foot']
    o = Instance('radio_mast',(*plan['at'],foot))
    o.post('shaft','aluminium',0,0,0,plan['top']-foot-.4,.55,.32,20)
    for middle,radius,height in plan['platforms']:
        z = middle-foot
        for k in range(3):
            turn = Matrix.Rotation(2*pi/3*k,3,'Z')
            o.beam('mount','metal',(0,0,z),turn @ Vector((radius,0,z)),.12)
            o.beam('mount','metal',turn @ Vector((radius,-radius*.8,z)),turn @ Vector((radius,radius*.8,z)),.1)
            for s in (-.75,-.25,.25,.75):
                o.box('antenna','trim',turn @ Vector((radius+.12,s*radius,z)),(.15,.3,height),turn)
    o.finish()


def far_posts():
    plan = json.loads((placements/'far_posts.json').read_text())
    for row in plan['lamps']:
        lamp(*row)
    poles(plan)
    lattice(*plan['lattice'])
    tube(plan['tube'])
