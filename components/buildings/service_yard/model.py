"""West service yard. Local +X faces east, Y runs along the gable."""
from parts import Instance, Matrix, np, site


def shell(name, front, width, depth, eave, peak, paint):
    o = Instance(name, 'building', front)
    half = width/2
    o.box('foundation', 'plinth', (-depth/2, 0, -.15), (depth, width, .50))
    section = [(-half, .095), (half, .095), (half, eave), (0, peak), (-half, eave)]
    vertices = [(x, y, z) for x in (0, -depth) for y, z in section]
    faces = [(0,1,2,3,4), (9,8,7,6,5)]
    faces.extend((i, i+5, (i+1)%5+5, (i+1)%5) for i in range(5))
    o.add('siding', paint, vertices, faces)
    slope = np.arctan2(peak-eave, half)
    run = half+.13
    for side in (-1, 1):
        rotation = Matrix.Rotation(-side*slope, 3, 'X')
        z = peak+.042-run*.5*np.tan(slope)
        o.box('roof', 'slate', (-depth/2, side*run*.5, z),
              (depth+.31, run/np.cos(slope), .096), rotation)
        o.box('fascia', 'trim', (.145, side*run*.5, z),
              (.04, run/np.cos(slope), .14), rotation)
        o.box('corner', 'trim', (.024, side*(half-.04), eave/2), (.054, .08, eave))
    # Horizontal folded siding and overhanging eaves visible in g1109 cam2.
    for z in np.arange(.18, peak-.05, .126):
        span = min(half, (peak-z)/np.tan(slope))
        o.box('lap', paint, (.005, 0, z), (.014, 2*span, .012))
        if z < eave:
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
    o = shell('yard_office', front, width, depth, eave, peak, 'trim')
    for y in (-4.21,-1.43):
        window(o, y, 1.79, 1.06, 1.42, 1, 2)
    window(o, 3.77, 1.64, 2.10, 1.82, 6, 4)
    o.box('jamb', 'white', (.049,.82,1.37), (.091,1.19,2.21))
    o.box('door', 'concrete', (.101,.82,1.33), (.052,1.02,2.09))
    o.box('transom', 'pane', (.13,.82,2.23), (.02,.91,.21))
    o.rod('knob', 'bronze', (.13,1.21,1.31), (.222,1.21,1.31), .037)
    o.box('landing', 'wood', (1.33,.4,.18), (2.65,3.18,.28))
    # The ramp runs south from the raised landing, parallel to the facade.
    for x in (.36,1.68):
        o.beam('handrail', 'wood', (x,-4.65,.78), (x,-1.19,1.23), .083)
        for k in np.linspace(0,1,17):
            y, z = -4.65+3.46*k, -.13+.45*k
            o.post('baluster','wood',x,y,z-.04,z+.92,.024,n=6)
    o.box('ramp', 'wood', (1.02,-2.92,.033), (1.43,3.50,.13),
          Matrix.Rotation(np.arctan2(.45,3.46),3,'X'))
    for a,b in [((.13,1.99),(2.65,1.99)), ((2.65,1.99),(2.65,-1.19)),
                ((2.65,-1.19),(1.68,-1.19)), ((.36,-1.19),(.13,-1.19))]:
        o.beam('handrail','wood',(*a,1.23),(*b,1.23),.085)
        for x,y in np.linspace(a,b,round(np.linalg.norm(np.subtract(a,b))/.18)+1,endpoint=False):
            o.box('baluster','wood',(x,y,.765),(.044,.044,.935))
    # Closed south-facing cargo doors in the July photographs.
    for side in (-1,1):
        x = -depth/2+side*depth/4
        o.box('cargo_door','siding',(x,-width/2-.03,1.36),(depth/2-.04,.058,2.52))
        for offset in (-.3,.3):
            o.post('locking_bar','zinc',x+offset,-width/2-.09,.17,2.58,.023)
    o.finish()


def garage(front, width, depth, eave, peak):
    o = shell('yard_garage', front, width, depth, eave, peak, 'siding')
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
