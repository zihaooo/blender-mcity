"""Freeway guide signs on the gantries and the cantilever. Front +X, driver's right +Y.

Letter, shield and border sizes are those of the US sign standard: place names in
13 1/3-inch capitals (16 on the Exit 12 board), directions 12 inches, 30-inch route
markers with 15-inch numerals. The 2-inch border runs along the edge of the sheet; only
its corners are rounded, so that the ground colour shows outside them.
Positions, arrows and colours come from the photos of both drives, about ten of each
drive for every board, registered on the drawing and averaged.
"""
from math import atan2, cos, pi, sin, sqrt
from mcity.blender.parts import Instance
from components.shared.panel.model import rectangle, panel, IN
from components.shared.panel.alphabet import legend
from components.traffic_control.sign.guide.overhead_lettering import letters

FACE, INK = .004, .0045          # sign face, and what is printed on it


BACK = .062                      # depth of the planks behind the face
BORDER, CORNER = 2*IN, 8*IN      # width of the border and its outer radius


def sign(o,w,h,split=None,rest=.125,mounts=.3,extra=.06,back='aluminium'):
    """Square sheet with a border along its edge. Below `split` the sheet is an advisory panel.

    The uprights fill the room between the planks and their support, which starts `rest` behind the sheet.
    They are `extra` longer than the sheet is high."""
    panel(o,'substrate',back,-.004,0,rectangle(w,h,.012),depth=.007)
    rim = lambda d: rectangle(w-2*d,h-2*d,CORNER-d)
    if split is None:
        panel(o,'face','guide_green',FACE-.001,0,rectangle(w,h,.012))
        panel(o,'border','white',FACE,0,rim(0),holes=[rim(BORDER)])
    else:
        for label,mat,ink,low,high in (('face','guide_green','white',split,h/2),
                                       ('advisory','advisory_yellow','iron',-h/2,split)):
            box = [(-w/2,low),(w/2,low),(w/2,high),(-w/2,high)]
            panel(o,label,mat,FACE-.001,0,box)
            # The rim runs from the lower left corner counterclockwise: lower half first.
            band = []
            for d in (0,BORDER):
                loop = rim(d)
                n = len(loop)//2
                half = loop[:n] if low<split else loop[n:]
                band.append([(half[0][0],split),*half,(half[-1][0],split)])
            panel(o,'border',ink,FACE,0,band[0]+band[1][::-1])
    # The back is made of 6-inch extruded planks with a flange along each edge; two uprights carry it.
    n = round(h/.1524)
    for i in range(n+1):
        o.box('rib',back,(-(BACK+.004)/2,0,(h-.012)*(i/n-.5)),(BACK-.004,w-.004,.012))
    depth = max(.02,rest-BACK)
    for u in (-w*mounts,w*mounts):
        if depth<.05:
            o.box('mount','aluminium',(-BACK-depth/2,u,0),(depth,.165,h+extra))
            continue
        o.box('mount','aluminium',(-BACK-depth/2,u,0),(depth-.02,.008,h+extra))
        for x in (-BACK-.005,-BACK-depth+.005):
            o.box('mount','aluminium',(x,u,0),(.01,.165,h+extra))


def interstate(o,y,z,num,size=30*IN):
    """Route marker M1-1. Side arcs of radius 5/8 of the size, shallow arcs across the top."""
    k = size/36
    def outline(d):
        """Shield moved in by d (inches on the 36-inch marker)."""
        r = 22.5
        cx, cy = 4.5, 36-13.95-18
        side = r-d
        # Bottom tip on the centre line and top corner on the shallow top arc.
        low = cy-sqrt(side**2-cx**2)
        head = 18-d*1.02
        rise = head-cy
        corner = cx-sqrt(side**2-rise**2)
        a0, a1 = pi-atan2(rise,-(corner-cx)), pi+atan2(-(low-cy),cx)
        left = [(cx+side*cos(a0+(a1-a0)*i/14),cy+side*sin(a0+(a1-a0)*i/14)) for i in range(15)]
        # The middle of the top reaches the same height as its corners.
        dip = .98*(-corner/13.15)
        top = [(corner*(1-i/8),head-dip*sin(pi*i/8)) for i in range(1,8)]
        half = left[::-1]+top+[(0,head)]
        return half+[(-u,v) for u,v in half[-2:0:-1]]
    def cut(loop,low,high):
        """Part of the shield between two heights."""
        out = []
        for (u0,v0),(u1,v1) in zip(loop,loop[1:]+loop[:1]):
            for edge in sorted((low,high),key=lambda e:(e-v0)*(1 if v1>v0 else -1)):
                if min(v0,v1)<edge<max(v0,v1):
                    out.append((u0+(u1-u0)*(edge-v0)/(v1-v0),edge))
            if low<=v1<=high:
                out.append((u1,v1))
        return out
    place = lambda loop: [(y+u*k,v*k) for u,v in loop]
    panel(o,'route','white',INK,z,place(outline(0)))
    inner = outline(.75)
    panel(o,'route','route_blue',INK+.0004,z,place(cut(inner,-19,18-7.5-.75)))
    panel(o,'badge','route_red',INK+.0004,z,place(cut(inner,18-7.5,19)))
    legend(o,'INTERSTATE',INK+.0008,z+(18-3-1.875)*k,3.75*k,'white','C',y=y,width=23.4*k)
    height = 18*k
    width = height*.65
    letters(o,INK+.0008,z+(18-9.75-18)*k,height,
            [(num[0],y-width*.61,width),(num[1],y+width*.61,width)],'white','D','route_number')


def state(o,y,z,num,width=30*IN,height=30*IN):
    """White diamond of the Michigan trunk lines."""
    panel(o,'route','white',INK,z,[(y-width/2,0),(y,-height/2),(y+width/2,0),(y,height/2)])
    letters(o,INK+.0004,z-6*IN,12*IN,num,'iron','D','route_number')


def shape(o,outline,label='arrow'):
    panel(o,label,'white',INK,0,outline)


def bent(left,right,low,high):
    """Right turn arrow in this box: shaft from below, square elbow, head to the right."""
    k, m = (right-left)/.656, (high-low)/.524
    return [(left+(u+.322)*k,low+(v+.324)*m) for u,v in ((-.322,-.324),(-.192,-.324),(-.192,-.064),(.072,-.064),(.056,-.186),(.089,-.197),
                                  (.334,0),(.089,.2),(.056,.19),(.072,.067),(-.322,.067))]


def word(o,base,height,row,**look):
    letters(o,INK,base,height*IN,row,**look)


def rule(o,u0,u1,v,width=.05):
    panel(o,'rule','white',INK,v,[(u0,-width/2),(u1,-width/2),(u1,width/2),(u0,width/2)])


def lansing(o):
    interstate(o,-.803,.717,'96')
    word(o,.797,12,[('W',.126,.284),('E',.461,.206),('S',.776,.214),('T',1.058,.186)])
    rule(o,-.024,1.166,.604)
    word(o,-.267,40/3,[('L',-.908,.242),('a',-.586,.204),('n',-.256,.21),('s',.071,.186),('i',.313,.064),
                       ('n',.578,.21),('g',.911,.216)])
    side = [(.066,-.525),(.066,-.777),(.21,-.748),(.252,-.793)]
    shape(o,[(-.008-u,v) for u,v in side]+[(-.008,-1.104)]+[(u-.008,v) for u,v in side[::-1]])


def seven_mile(o):
    word(o,.749,12,[('E',-.275,.188),('X',.024,.22),('I',.273,.06),('T',.508,.196)])
    word(o,.713,15,[('1',1.018,.145),('2',1.355,.24)])
    rule(o,-1.778,1.778,.515)
    word(o,-.208,16,[('7',-1.232,.262),('M',-.586,.368),('i',-.199,.078),('l',.06,.12),('e',.383,.292)],low=.82,tall=1.09)
    word(o,-.95,16,[('R',-.636,.29),('d',-.201,.285)],low=.82,tall=1.09)
    shape(o,[(1.361,.079),(.957,-.067),(.971,-.114),(1.112,-.186),(.851,-.566),(.968,-.648),(1.219,-.27),
             (1.322,-.355),(1.374,-.347)])


def grand_river(o):
    state(o,-.428,.317,[('5',-.428,.205)])
    word(o,-.67,40/3,[('G',-1.971,.27),('d',-1.653,.214),('R',-1.151,.266),('i',-.867,.063),('v',-.607,.24),
                      ('e',-.307,.216),('r',-.028,.155),('A',.501,.328),('v',.838,.246),('e',1.147,.218)])
    shape(o,[(2.107,.363),(1.667,.335),(1.659,.285),(1.757,.214),(1.521,.02),(1.521,-.361),(1.7,-.361),
             (1.7,-.084),(1.839,.037),(1.924,-.063),(1.982,-.063)])


def flint(o):
    interstate(o,-1.278,.315,'75')
    word(o,.381,12,[('N',-.511,.256)])
    word(o,.383,10,[('O',-.184,.236),('R',.113,.186),('T',.366,.176),('H',.634,.198)])
    word(o,-.688,40/3,[('F',-.964,.208),('l',-.7,.108),('i',-.521,.067),('n',-.231,.24),('t',.067,.166)],low=.81,tall=1.08)
    shape(o,bent(.985,1.652,-.279,.261))


BOARDS = {'Lansing':lansing,'7 Mile':seven_mile,'Gd River Ave':grand_river,'Flint':flint}


def guide_boards(boards,slew,reach):
    """Boards at their MAP centre, facing north (1) or south (-1). `reach` gives the distance back to the truss.
    `lean` is the slope of the face, positive when its top lies back, `roll` the rise of its edges to the reader's right.
    `back` is the material of the planks, one board is weathered brown."""
    for x,y,z,w,h,place,facing,mounts,lean,back,*roll in boards:
        o = Instance('guide_board',(x,y,z),facing*pi/2+slew)
        o.obj.rotation_euler.y = -lean
        o.obj.rotation_euler.x = sum(roll)
        o.obj['variant'] = place
        sign(o,w,h,rest=reach(x,y)-.051,mounts=mounts,back=back)
        BOARDS[place](o)
        o.finish()


def exit_board(x,y,z,arm):
    """Board on the two arms of radius `arm` that start at (x,y). Returns the places of its uprights along them."""
    w,h = 3.962,2.591
    lean, mounts, along = .049, .296, 5.843
    o = Instance('exit_board',(x+along,y+.265,z-.93),pi/2-.0124)
    o.obj.rotation_euler.y = -lean
    sign(o,w,h,split=-.688,rest=.222,mounts=mounts,extra=.02)
    state(o,-1.147,.619,[('1',-1.379,.075),('0',-1.188,.212),('2',-.946,.2)],1.132,.838)
    word(o,.696,12,[('E',-.199,.206),('A',.11,.274),('S',.458,.21),('T',.751,.195)])
    rule(o,-.294,.854,.52,.047)
    word(o,-.356,40/3,[('8',-1.483,.266),('M',-.926,.316),('i',-.593,.063),('I',-.398,.063),('e',-.15,.212),
                       ('R',.349,.272),('d',.664,.212)])
    shape(o,bent(1.112,1.745,-.033,.509))
    letters(o,INK,-1.093,10*IN,[('R',-1.251,.212),('A',-.991,.244),('M',-.694,.246),('P',-.401,.21),
                               ('M',.739,.248),('P',1.028,.216),('H',1.286,.218)],'iron')
    letters(o,INK,-1.12,12*IN,[('1',.005,.11),('5',.239,.246)],'iron')
    o.finish()
    return along-w*mounts, along+w*mounts
