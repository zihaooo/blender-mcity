"""What closes the four corners of the shop rows: ribbed walls, one with a door, framed insect screens, a timber post and a header."""
from components.structure.town_front.cladding import bar, border, screen, sheet, trims
from mcity.blender.parts import Instance, Vector, angle, base, ground, site

SHEET = 'wall_panel'


def door(o, lo, hi, foot, head):
    """Door in its casing, with a window in two panes above two panels. lo, hi and head are the outside of the casing."""
    edge = .043
    for u in (lo,hi-edge):
        bar(o,'jamb','trim',u,u+edge,foot,head-edge,-.012,.05)
    bar(o,'head','trim',lo,hi,head-edge,head,-.012,.05)
    a,b,top = lo+edge+.004,hi-edge-.004,head-edge-.012
    # Leaf around the window, measured from its edges.
    left,right,low,high = a+.122,b-.102,foot+.915,top-.133
    for u,v,z0,z1 in ((a,left,foot,top),(right,b,foot,top),(left,right,foot,low),(left,right,high,top)):
        bar(o,'door','trim',u,v,z0,z1,.004,.045)
    border(o,'bead','trim',left-.018,right+.018,low-.018,high+.018,.018,-.002,.004)
    mid = (low+high)/2
    bar(o,'bead','trim',left,right,mid-.013,mid+.013,-.002,.03)
    bar(o,'glass','glass_bronze',left,right,low,high,.02,.025)
    for u,v in ((left-.018,left+.172),(right-.178,right+.012)):
        border(o,'panel','trim',u,v,foot+.18,foot+.79,.016,-.005,.004)
        bar(o,'panel','trim',u+.035,v-.035,foot+.215,foot+.755,-.003,.004)
    o.rod('pull','aluminium',(right+.066,-.028,foot+.94),(right+.066,-.028,foot+1.06),.008)
    for z in (.94,1.06):
        o.rod('pull','aluminium',(right+.066,-.028,foot+z),(right+.066,.006,foot+z),.008)


def corner_walls():
    for row in site['corner_walls']:
        a,b = row['line']
        o = Instance('end_wall',base(a),angle(a,b))
        z = lambda level: level-o.start.z
        length = (Vector(b)-Vector(a)).length
        foot,low,high = (z(row[k]) for k in ('floor','foot','top'))
        rib = row['rib']
        if 'door' in row:
            lo,hi,head = row['door']
            sheet(o,SHEET,.004,lo,low,high,rib)
            sheet(o,SHEET,hi,length-.004,low,high,rib)
            sheet(o,SHEET,lo,hi,z(head),high,rib)
            door(o,lo,hi,foot,z(head))
            bar(o,'trim',SHEET,0,lo,low,low+.03,0,.031)
            bar(o,'trim',SHEET,hi,length,low,low+.03,0,.031)
            bar(o,'trim',SHEET,0,.03,low+.03,high-.048,-.004,.045)
            bar(o,'trim',SHEET,0,length,high-.048,high,-.001,.031)
            bar(o,'trim',SHEET,length-.022,length,low+.03,high-.048,0,.031)
        else:
            sheet(o,SHEET,.004,length-.004,low,high,rib)
            trims(o,SHEET,0,length,low,high,low=.03)
        # Steel stud frame behind the sheet.
        bar(o,'track','metal',0,length,foot,foot+.04,.032,.122)
        bar(o,'track','metal',0,length,high-.05,high-.01,.032,.122)
        for u in row['studs']:
            bar(o,'stud','metal',u-.02,u+.02,foot+.04,high-.05,.032,.122)
        o.finish()


def corner_screens():
    for row in site['corner_screens']:
        a,b = row['line']
        o = Instance('end_wall',base(a),angle(a,b))
        z = lambda level: level-o.start.z
        for u0,u1,low,high,mat,back,*rail in row['screens']:
            screen(o,u0,u1,z(low),z(high),mat,back,*[z(r) for r in rail])
        for label,mat,u0,u1,low,high,y0,y1 in row.get('bars',[]):
            bar(o,label,mat,u0,u1,z(low),z(high),y0,y1)
        o.finish()


def end_wall():
    corner_walls()
    corner_screens()
