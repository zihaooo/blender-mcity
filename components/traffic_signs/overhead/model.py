"""Freeway guide signs on the gantries and the cantilever. Front +X, driver's right +Y.

Letter, shield and border sizes are those of the US sign standard: place names in
13 1/3-inch capitals (16 on the Exit 12 board), directions 12 inches, 30-inch route
markers with 15-inch numerals, 2-inch border. They agree with both drives to 1 cm.
Positions, arrows and colours come from the rectified photos.
"""
from math import atan2, cos, pi, sin, sqrt
from mcity.blender.parts import Instance
from components.traffic_signs.panel.model import rectangle, panel, IN
from components.traffic_signs.panel.alphabet import legend
from components.traffic_signs.overhead.lettering import letters

FACE, INK = .004, .0045          # sign face, and what is printed on it


BACK = .062                      # depth of the planks behind the face


def sign(o,w,h,split=None,rest=.125,mounts=.3,extra=.06,back='aluminium'):
    """Square sheet with a rounded border inside. Below `split` the sheet is an advisory panel.

    The uprights fill the room between the planks and their support, which starts `rest` behind the sheet.
    They are `extra` longer than the sheet is high."""
    panel(o,'substrate',back,-.004,0,rectangle(w,h,.012),depth=.007)
    rim = lambda d: rectangle(w-2*d,h-2*d,.24-d)
    if split is None:
        panel(o,'face','guide_green',FACE-.001,0,rectangle(w,h,.012))
        panel(o,'border','white',FACE,0,rim(.02),holes=[rim(.071)])
    else:
        for label,mat,ink,low,high in (('face','guide_green','white',split,h/2),
                                       ('advisory','advisory_yellow','iron',-h/2,split)):
            box = [(-w/2,low),(w/2,low),(w/2,high),(-w/2,high)]
            panel(o,label,mat,FACE-.001,0,box)
            # The rim runs from the lower left corner counterclockwise: lower half first.
            band = []
            for d in (.02,.071):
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


def bent(y,z):
    """Right turn arrow: shaft from below, square elbow, head to the right."""
    return [(y+u,z+v) for u,v in ((-.322,-.324),(-.192,-.324),(-.192,-.064),(.072,-.064),(.056,-.186),(.089,-.197),
                                  (.334,0),(.089,.2),(.056,.19),(.072,.067),(-.322,.067))]


def word(o,base,height,row):
    letters(o,INK,base,height*IN,row)


def rule(o,u0,u1,v,width=.05):
    panel(o,'rule','white',INK,v,[(u0,-width/2),(u1,-width/2),(u1,width/2),(u0,width/2)])


def lansing(o):
    interstate(o,-.80,.725,'96')
    word(o,.809,12,[('W',.126,.284),('E',.459,.206),('S',.775,.214),('T',1.054,.186)])
    rule(o,-.02,1.16,.614)
    word(o,-.272,40/3,[('L',-.907,.242),('a',-.586,.204),('n',-.257,.21),('s',.069,.186),('i',.311,.064),
                       ('n',.578,.21),('g',.906,.208)])
    side = [(.063,-.543),(.063,-.785),(.2,-.757),(.24,-.8)]
    shape(o,[(-u,v) for u,v in side]+[(0,-1.09)]+side[::-1])


def seven_mile(o):
    word(o,.738,12,[('E',-.28,.2),('X',.016,.21),('I',.268,.06),('T',.498,.19)])
    word(o,.71,15,[('1',1.014,.145),('2',1.348,.236)])
    rule(o,-1.78,1.78,.506)
    word(o,-.229,16,[('7',-1.234,.26),('M',-.592,.368),('i',-.206,.078),('l',.052,.115),('e',.376,.288)])
    word(o,-.967,16,[('R',-.644,.288),('d',-.206,.27)])
    shape(o,[(1.362,.052),(.962,-.09),(.975,-.135),(1.11,-.205),(.86,-.565),(.972,-.645),(1.212,-.285),
             (1.31,-.368),(1.36,-.36)])


def grand_river(o):
    state(o,-.439,.313,[('5',-.439,.205)])
    word(o,-.663,40/3,[('G',-1.964,.268),('d',-1.645,.216),('R',-1.153,.27),('i',-.871,.067),('v',-.617,.234),
                       ('e',-.32,.216),('r',-.034,.157),('A',.477,.314),('v',.813,.234),('e',1.116,.216)])
    shape(o,[(2.06,.363),(1.64,.335),(1.632,.285),(1.727,.216),(1.498,.025),(1.498,-.343),(1.672,-.343),
             (1.672,-.073),(1.806,.046),(1.888,-.052),(1.945,-.052)])


def flint(o):
    interstate(o,-1.278,.298,'75')
    word(o,.384,12,[('N',-.518,.252)])
    word(o,.387,10,[('O',-.192,.234),('R',.106,.184),('T',.358,.17),('H',.628,.194)])
    word(o,-.693,40/3,[('F',-.972,.21),('l',-.708,.105),('i',-.525,.067),('n',-.239,.238),('t',.057,.168)])
    shape(o,bent(1.316,.068))


BOARDS = {'Lansing':lansing,'7 Mile':seven_mile,'Gd River Ave':grand_river,'Flint':flint}


def guide_boards(boards,slew,reach):
    """Boards at their MAP centre, facing north (1) or south (-1). `reach` gives the distance back to the truss.
    `lean` is the slope of the face, positive when its top lies back.
    `back` is the material of the planks, one board is weathered brown."""
    for x,y,z,w,h,place,facing,mounts,lean,back in boards:
        o = Instance('guide_board',(x,y,z),facing*pi/2+slew)
        o.obj.rotation_euler.y = -lean
        o.obj['variant'] = place
        sign(o,w,h,rest=reach(x,y)-.051,mounts=mounts,back=back)
        BOARDS[place](o)
        o.finish()


def exit_board(x,y,z,arm):
    """Board on the two arms of radius `arm` that start at (x,y). Returns the places of its uprights along them."""
    w,h = 3.962,2.591
    lean, mounts, along = .056, .296, 5.823
    o = Instance('exit_board',(x+along,y+.23,z-.93),pi/2-.0124)
    o.obj.rotation_euler.y = -lean
    sign(o,w,h,split=-.68,rest=.18,mounts=mounts,extra=.02)
    state(o,-1.18,.61,[('1',-1.402,.075),('0',-1.216,.205),('2',-.97,.196)],1.1,.82)
    word(o,.682,12,[('E',-.242,.2),('A',.07,.27),('S',.422,.205),('T',.714,.185)])
    rule(o,-.33,.80,.513,.045)
    word(o,-.341,40/3,[('8',-1.5,.264),('M',-.952,.312),('i',-.624,.063),('l',-.43,.095),('e',-.186,.21),
                       ('R',.318,.268),('d',.636,.21)])
    shape(o,bent(1.394,.233))
    letters(o,INK,-1.055,10*IN,[('R',-1.268,.21),('A',-1.012,.24),('M',-.718,.244),('P',-.424,.208),
                                ('M',.708,.248),('P',1.002,.22),('H',1.262,.22)],'iron')
    letters(o,INK,-1.093,12*IN,[('1',-.026,.11),('5',.216,.24)],'iron')
    o.finish()
    return along-w*mounts, along+w*mounts
