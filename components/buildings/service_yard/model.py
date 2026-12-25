"""West service yard: a cargo container behind a gabled siding front, and the steel garage.

Local +X faces east, Y runs along the front. All sizes are read on the unrolled fronts, July and November.
"""
from math import cos, sin

from mcity.blender.parts import Instance, Matrix, np, site


def frame(o, label, mat, x, y, z, w, h, bar, depth):
    """Four bars around an opening of w by h."""
    for s in (-1,1):
        o.box(label,mat,(x,y+s*(w-bar)/2,z),(depth,bar,h))
        o.box(label,mat,(x,y,z+s*(h-bar)/2),(depth,w-2*bar,bar))


def sash(o, y, z, w, h, columns, rows):
    """Glass with thin bars, `rows` and `columns` of panes."""
    o.box('glass','window',(.03,y,z),(.012,w,h))
    for i in range(1,columns):
        o.box('mullion','white',(.042,y+(i/columns-.5)*w,z),(.012,.016,h))
    for j in range(1,rows):
        o.box('transom','white',(.042,y,z+(j/rows-.5)*h),(.012,w,.016))


def window(o, y, z, w, h, casing, panes, wide=1):
    """Double-hung window: casing, frame and two sashes. `panes` = (columns, rows) of the upper and the lower sash."""
    if casing:
        frame(o,'casing','trim',.018,y,z,w,h,casing,.036)
        w,h = w-2*casing,h-2*casing
    frame(o,'frame','white',.027,y,z,w,h,.05,.054)
    w,h = (w-.1-.06*(wide-1))/wide,(h-.1-.05)/2
    for k in range(wide):
        c = y+(k-(wide-1)/2)*(w+.06)
        o.box('meeting_rail','white',(.034,c,z),(.05,w,.05))
        if k:
            o.box('mullion','white',(.034,c-w/2-.03,z),(.05,.06,2*h+.05))
        for s,(columns,rows) in zip((1,-1),panes):
            sash(o,c,z+s*(h+.05)/2,w,h,columns,rows)


def container(o, x, length, z, height, depth):
    """High-cube cargo container on its long side, doors at the south end."""
    y,top,back = length/2,z+height,x-depth
    o.box('body','oxide',(x-depth/2,.03,z+height/2),(depth-.12,length-.14,height-.12))
    for a in (x-.08,back+.08):
        for s in (-1,1):
            o.box('corner_post','oxide',(a,s*(y-.08),z+height/2),(.16,.16,height))
        for q in (z+.08,top-.06):
            front = a == x-.08
            o.box('side_rail','oxide_dark' if front and q < z+.1 else 'oxide',(a+(.04 if front else -.05),0,q),(.06,length-.32,.12))
    for q in (z+.08,top-.07):
        o.box('end_rail','oxide',(x-depth/2,-y+.05,q),(depth-.32,.1,.14))
        o.box('end_rail','oxide',(x-depth/2,y-.05,q),(depth-.32,.1,.14))
    # Folded steel of the long side; only its foot shows below the siding.
    for k in range(int((length-.4)/.28)):
        o.box('fold','oxide_dark',(x-.045,-y+.34+k*.28,z+.3),(.036,.14,.5))
    leaf = (depth-.34)/2
    for s in (-1,1):
        c = x-depth/2+s*(leaf/2+.005)
        o.box('cargo_door','oxide',(c,-y+.045,z+height/2),(leaf,.05,height-.3))
        for q in (.62,1.24,1.86,2.42):
            o.box('door_fold','oxide',(c,-y+.012,z+q),(leaf-.1,.02,.07))
        for a in (-.24,.24):
            o.post('locking_bar','zinc',c+a,-y-.03,z+.1,top-.12,.02,n=10)
            for q in (.35,1.4,2.5):
                o.box('bar_guide','oxide',(c+a,-y-.012,z+q),(.09,.05,.05))
            o.box('door_handle','zinc',(c+a-.09*s,-y-.045,z+1.0),(.24,.018,.035))


def office(front, width, eave, peak, foot, pitch, box):
    """A flat gabled front of vinyl siding on the long side of a container. There is no roof behind it."""
    o = Instance('yard_office',front)
    half,thick = width/2,.05
    slope = np.arctan2(peak-eave,half)
    outline = [(-half,foot),(half,foot),(half,eave),(0,peak),(-half,eave)]
    vertices = [(x,y,z) for x in (0,-thick) for y,z in outline]
    faces = [(0,1,2,3,4),(9,8,7,6,5)]+[(i,i+5,(i+1)%5+5,(i+1)%5) for i in range(5)]
    o.add('siding','office_siding',vertices,faces)
    for z in np.arange(foot+pitch,peak-.05,pitch):
        o.box('lap','office_siding',(.005,0,z),(.014,2*min(half,(peak-z)/np.tan(slope)),.012))
    for s in (-1,1):
        o.beam('drip_edge','trim',(-.02,s*(half+.012),eave+.012),(-.02,0,peak+.016),.075,.024)
        o.box('corner','office_siding',(.004,s*(half-.02),(foot+eave)/2),(.03,.05,eave-foot))
    # Vent pipe behind the ridge.
    o.post('vent_pipe','zinc',-.09,0,peak-.4,peak+.27,.022,n=10)
    container(o,**box)
    for y in (-4.24,-1.355):
        window(o,y,1.707,1.11,1.43,.12,((1,1),(1,1)))
    window(o,3.74,1.54,2.04,1.72,.11,((3,2),(3,2)),2)
    # Six-panel door in a wide casing, and the lamp beside it.
    frame(o,'jamb','trim',.02,.78,1.385,1.225,2.23,.165,.04)
    o.box('door','white',(.018,.79,1.33),(.03,.89,2.03))
    for a in (-.2,.2):
        for z,h in ((.62,.62),(1.42,.72),(2.08,.3)):
            o.box('door_panel','white',(.036,.79+a,z),(.008,.27,h))
    for z in (1.06,1.2):
        o.rod('knob','bronze',(.03,1.15,z),(.09,1.15,z),.03)
    o.box('wall_lamp','iron',(.03,1.64,2.29),(.06,.09,.1))
    o.rod('wall_lamp','iron',(.09,1.64,2.3),(.12,1.64,2.13),.035,.06,n=16)
    deck(o)
    o.finish()


def deck(o):
    """Raised landing with a ramp to the south, both against the front. The wall side has no rail."""
    (left,right),reach,top = (-1.04,1.975),3.0,.255
    foot,toe,side = -3.75,-.06,1.16                 # start, height and width of the ramp
    fall = lambda y: toe+(top-toe)*(y-foot)/(left-foot)
    o.box('landing','deck_board',(reach/2,(left+right)/2,top-.02),(reach,right-left,.04))
    o.box('skirt_board','deck_board',(reach-.03,(left+right)/2,top/2-.08),(.04,right-left-.02,top+.1))
    for y in (left+.03,right-.03):
        o.box('skirt_board','deck_board',(reach/2-.02,y,top/2-.08),(reach-.05,.04,top+.1))
    for z0,z1,name in ((-.04,0,'ramp'),(-.3,-.04,'ramp_side')):
        x0,x1 = (0,side) if name == 'ramp' else (side-.05,side-.01)
        pts = [(x,y,fall(y)+z) for x in (x0,x1) for y,z in ((foot,z0),(left,z0),(left,z1),(foot,z1))]
        o.add(name,'deck_board',pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    s,w,e = left+.07,right-.10,reach-.11
    rails = [((side-.06,-3.48,fall(-3.48)),(side-.06,s,top)),((side-.06,s,top),(e,s,top)),
             ((e,s,top),(e,w,top)),((e,w,top),(.06,w,top))]
    wood = 'weathered_wood'
    for a,b in rails:
        a,b = np.array(a),np.array(b)
        o.beam('handrail',wood,a+(0,0,.915),b+(0,0,.915),.14,.04)
        o.beam('top_rail',wood,a+(0,0,.86),b+(0,0,.86),.04,.09)
        o.beam('bottom_rail',wood,a+(0,0,.10),b+(0,0,.10),.04,.09)
        count = round(np.linalg.norm(b-a)/.145)
        for k in range(1,count):
            p = a+(b-a)*k/count
            o.box('baluster',wood,(*p[:2],p[2]+.48),(.035,.035,.78))
        for p in (a,(a+b)/2,b):
            o.box('newel',wood,(*p[:2],p[2]+.44),(.09,.09,.9))


def gable(o, label, mat, x0, x1, run, drop, under, over):
    """A mitred gable strip from x0 to x1: `drop` lower at `run` from the ridge, between the two ridge heights."""
    line = [(-run,under-drop),(0,under),(run,under-drop),(run,over-drop),(0,over),(-run,over-drop)]
    o.add(label,mat,[(x,y,z) for x in (x0,x1) for y,z in line],
          [(1,0,5,4),(2,1,4,3),(6,7,10,11),(7,8,9,10)]+[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)])


def garage(front, yaw, roll, width, depth, eave, peak, band, pitch):
    """Steel garage. It leans with the slab it stands on: `roll` lifts its north side."""
    o = Instance('yard_garage',front,yaw)
    o.obj.rotation_euler.x = roll
    half = width/2
    slope = np.arctan2(peak-eave,half)
    o.box('foundation','plinth',(-depth/2,0,-.2),(depth-.02,width-.02,.39))
    walls = lambda z0,z1: [(x,y,z) for x in (0,-depth) for y,z in ((-half,z0),(half,z0),(half,z1),(-half,z1))]
    sides = [(0,1,2,3),(7,6,5,4),(1,5,6,2),(4,0,3,7)]
    o.add('skirt','garage_skirt',walls(-.05,band),sides)
    o.add('siding','garage_siding',walls(band,eave),sides)
    for x,order in ((0,(0,1,2)),(-depth,(2,1,0))):
        o.add('siding','garage_siding',[(x,-half,eave),(x,half,eave),(x,0,peak)],[order])
    for z in np.arange(band%pitch,peak-.05,pitch):
        mat = 'garage_skirt' if z < band-.01 else 'garage_siding'
        o.box('lap',mat,(.004,0,z),(.02,2*min(half,(peak-z)/np.tan(slope)),.022))
        if z < eave:
            for s in (-1,1):
                o.box('lap',mat,(-depth/2,s*(half+.004),z),(depth,.02,.022))
    run,over = half+.13,.15
    drop = run*np.tan(slope)
    gable(o,'roof','roofing',-depth-over,over,run,drop,peak+.02,peak+.075)
    for x in (over,-depth-over-.03):
        gable(o,'fascia','trim',x,x+.03,run+.01,drop,peak-.025,peak+.09)
    for s in (-1,1):
        o.box('eave_trim','trim',(-depth/2,s*(run+.005),peak+.03-drop),(depth+2*over,.03,.1))
        for x in (.004,-depth-.004):
            o.box('corner','trim',(x,s*(half-.045),eave/2-.02),(.03,.1,eave+.04))
            o.box('corner','trim',(x-.02*(1 if x > 0 else -1),s*(half+.004),eave/2-.02),(.05,.02,eave+.04))
    # Roll-up door, closed in both drives, set back behind its casing.
    y,w,h = -1.40,3.115,2.47
    for s in (-1,1):
        o.box('door_casing','white',(.02,y+s*(w/2-.03),h/2),(.05,.06,h))
    o.box('door_casing','white',(.02,y,h-.03),(.05,w,.06))
    o.box('door_top','box_white',(.008,y,h-.16),(.014,w-.12,.2))
    ribs = 24
    rise = (h-.26)/ribs
    for k in range(ribs):
        o.box('overhead_door','white',(.012,y,(k+.5)*rise),(.02,w-.12,rise-.008))
    o.box('door_back','white',(.006,y,(h-.26)/2),(.006,w-.12,h-.26))
    for s in (-1,1):
        o.box('handle','iron',(.032,y+s*1.40,1.09),(.03,.17,.05))
    for y in (.813,2.60):
        window(o,y,1.70,.65,.955,0,((2,2),(1,1)))
    o.box('side_door','white',(-1.32,-half-.021,1.05),(1.0,.043,2.08))
    o.box('side_window','window',(-1.32,-half-.05,1.6),(.16,.02,.16),Matrix.Rotation(np.pi/4,3,'Y'))
    o.rod('side_knob','zinc',(-1.74,-half-.04,1.0),(-1.74,-half-.1,1.0),.03)
    o.finish()


def service_yard():
    plan = site['service_yard']
    office(**plan['office'])
    garage(**plan['garage'])
