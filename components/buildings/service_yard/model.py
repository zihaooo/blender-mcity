"""West service yard. Local +X faces east, Y runs along the gable."""
from mcity.blender.parts import Instance, Matrix, np, site


def shell(name, front, width, depth, eave, peak, paint, body=None):
    """Gabled box. With `body`, only the front is clad: a container behind a siding face."""
    o = Instance(name,front)
    half = width/2
    o.box('foundation', 'plinth', (-depth/2, 0, -.15), (depth, width, .50))
    section = [(-half, .095), (half, .095), (half, eave), (0, peak), (-half, eave)]
    vertices = [(x, y, z) for x in (0, -depth) for y, z in section]
    faces = [(0,1,2,3,4), (9,8,7,6,5)]
    faces.extend((i, i+5, (i+1)%5+5, (i+1)%5) for i in range(5))
    if body:
        o.add('siding', paint, vertices, faces[:1])
        o.add('body', body, vertices, faces[1:])
        o.box('sill', body, (.004, 0, .24), (.02, width, .24))
    else:
        o.add('siding', paint, vertices, faces)
    slope = np.arctan2(peak-eave, half)
    run = half+.13
    for side in (-1, 1):
        rotation = Matrix.Rotation(-side*slope, 3, 'X')
        z = peak+.042-run*.5*np.tan(slope)
        o.box('roof', 'slate', (-depth/2, side*run*.5, z),
              (depth+.31, run/np.cos(slope), .096), rotation)
        o.box('fascia', paint if body else 'trim', (.145, side*run*.5, z),
              (.04, run/np.cos(slope), .14), rotation)
        o.box('corner', body or 'trim', (.024, side*(half-.04), eave/2), (.054, .08, eave))
    # Horizontal folded siding and overhanging eaves visible in g1109 cam2.
    for z in np.arange(.39 if body else .18, peak-.05, .126):
        span = min(half, (peak-z)/np.tan(slope))
        o.box('lap', paint, (.005, 0, z), (.014, 2*span, .012))
        if z < eave and not body:
            for side in (-1,1):
                o.box('lap', paint, (-depth/2, side*(half+.005), z), (depth,.014,.012))
    return o


def window(o, y, z, w, h, columns, rows):
    o.box('casing', 'white', (.043,y,z), (.075,w,h))
    o.box('glass', 'window', (.084,y,z), (.016,w-.16,h-.16))
    for i in range(1, columns):
        o.box('mullion', 'trim', (.103,y+(i/columns-.5)*(w-.16),z),
              (.029,.054 if i*2 == columns else .022,h-.13))
    for j in range(1, rows):
        o.box('transom', 'trim', (.103,y,z+(j/rows-.5)*(h-.16)),
              (.031,w-.13,.053 if j*2 == rows else .023))


def office(front, width, depth, eave, peak):
    o = shell('yard_office', front, width, depth, eave, peak, 'office_siding', 'oxide')
    for y in (-4.21,-1.43):
        window(o, y, 1.79, 1.06, 1.42, 1, 2)
    window(o, 3.77, 1.64, 2.10, 1.82, 6, 4)
    o.box('jamb', 'white', (.049,.82,1.37), (.091,1.19,2.21))
    o.box('door', 'white', (.101,.82,1.33), (.052,1.02,2.09))
    o.rod('knob', 'bronze', (.13,1.21,1.31), (.222,1.21,1.31), .037)
    # Raised landing with a ramp to the south, both against the facade. The
    # wall side has no rail. Square posts stand at every change of direction.
    edge,front_edge = (-1.28,2.02),2.93
    o.box('landing','wood',(front_edge/2,sum(edge)/2,.18),(front_edge,edge[1]-edge[0],.28))
    foot,run = -3.98,edge[0]+3.98
    o.box('ramp','wood',(.6,(foot+edge[0])/2,.09),(1.2,run+.02,.13),
          Matrix.Rotation(np.arctan2(.3,run),3,'X'))
    rails = [((1.16,foot,.0),(1.16,edge[0],.3)),((1.16,edge[0],.3),(front_edge,edge[0],.3)),
             ((front_edge,edge[0],.3),(front_edge,edge[1],.3)),((front_edge,edge[1],.3),(.08,edge[1],.3))]
    for a,b in rails:
        a,b = np.array(a),np.array(b)
        o.beam('handrail','wood',a+(0,0,.96),b+(0,0,.96),.13,.045)
        o.beam('bottom_rail','wood',a+(0,0,.13),b+(0,0,.13),.045,.09)
        count = round(np.linalg.norm(b-a)/.15)
        for k in range(1,count):
            p = a+(b-a)*k/count
            o.box('baluster','wood',(*p[:2],p[2]+.53),(.035,.035,.82))
        for p in (a,(a+b)/2,b):
            o.box('newel','wood',(*p[:2],p[2]+.46),(.09,.09,1.02))
    # Closed south-facing cargo doors in the July photographs.
    for side in (-1,1):
        x = -depth/2+side*depth/4
        o.box('cargo_door','oxide',(x,-width/2-.03,1.36),(depth/2-.04,.058,2.52))
        for offset in (-.3,.3):
            o.post('locking_bar','zinc',x+offset,-width/2-.09,.17,2.58,.023)
    o.finish()


def garage(front, width, depth, eave, peak):
    o = shell('yard_garage', front, width, depth, eave, peak, 'garage_siding')
    o.box('skirt','slate',(.018,0,.39),(.021,width,.72))
    o.box('track','slate',(.047,-1.51,1.22),(.086,3.29,2.6))
    for i in range(5):
        o.box('overhead_door','white',(.1,-1.51,.239+i*.49),(.047,3.13,.483))
    for side in (-1,1):
        o.box('handle','iron',(.13,-1.51+1.38*side,1.0),(.033,.16,.064))
    for y in (.72,2.41):
        window(o,y,1.69,.68,1.06,2,2)
    o.box('side_door','white',(-1.78,-width/2-.021,1.04),(.95,.043,2.1))
    o.box('side_window','window',(-1.78,-width/2-.06,1.54),(.23,.025,.23),
          Matrix.Rotation(np.pi/4,3,'Y'))
    o.finish()


def service_yard():
    plan = site['service_yard']
    office(**plan['office'])
    garage(**plan['garage'])
