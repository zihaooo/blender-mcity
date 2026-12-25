"""Mcity shuttle stop board and pictogram."""
from mcity.blender.parts import cos, pi, sin
from components.traffic_signs.panel.alphabet import spaced
from components.traffic_signs.panel.model import INK, board, disc, panel, rectangle, stroke

# Letters in mm from the plate centre, and the block M in percent of half its width and height, at g1571/2, g2767/3 and N24 6209/2.
SHUTTLE = [('S',-137,-99),('H',-95,-55),('U',-49,-13),('T',-11,25),('T',27,62),('L',65,98),('E',100,135)]
STOP = [('S',-83,-40),('T',-41,-3),('O',-1,43),('P',44,84)]
M = [(-100,100),(-45,100),(0,28),(45,100),(100,100),(100,55),(84,55),(84,-55),(100,-55),(100,-100),(24,-100),(24,-55),(42,-55),
     (42,12),(0,-62),(-42,12),(-42,-55),(-24,-55),(-24,-100),(-100,-100),(-100,-55),(-84,-55),(-84,55),(-100,55)]


def shuttle(o,z):
    # A 12 x 18 in white board: the bus above, the words on navy below, a thin navy rim.
    u = board(o,z,.305,.457,'white',inset=.005,border=.005,ink='sign_navy')
    foot = [(.115*s+.0275*cos(a),-.1910+.0275*sin(a)) for s,b in ((-1,pi),(1,1.5*pi)) for a in (b+i*pi/16 for i in range(9))]
    panel(o,'band','sign_navy',u,z,[(-.1425,-.005),*foot,(.1425,-.005)])
    # Roof: a level middle and two quarter ellipses down to the waist.
    arch = [(-.050-.0585*cos(i*pi/24),.106+.0615*sin(i*pi/24)) for i in range(13)]
    stroke(o,u,z,[(-.1085,.100),*arch,*((-y,v) for y,v in reversed(arch)),(.1085,.100)],.009,mat='sign_navy')
    for y in (-.0435,.049):
        panel(o,'window_post','aluminium',u,z+.1345,[(y-.0032,-.029),(y+.0032,-.029),(y+.0032,.029),(y-.0032,.029)])
    panel(o,'bus','sign_navy',u,z,[(-.117,.049),(.117,.049),(.117,.067),(.113,.069),(.113,.106),(-.113,.106),(-.113,.069),(-.117,.067)])
    for y in (-.077,.077):
        disc(o,u+INK,y,z+.055,.0195,'sign_navy')
        disc(o,u+2*INK,y,z+.055,.0175,'white')
    o.text('city',(u+2*INK,.024,z+.079),.031,'aluminium')
    panel(o,'block_m','logo',u+INK,z+.0793,[(-.0258+.000207*a,.0001375*b) for a,b in M])
    spaced(o,u+INK,z-.071,.057,SHUTTLE,'bold','logo')
    spaced(o,u+INK,z-.155,.057,STOP,'bold','logo')
    for h in (.191,-.186):
        o.rod('bolt','zinc',(u+INK,0,z+h),(u+INK+.006,0,z+h),.0085,.006,n=16)
