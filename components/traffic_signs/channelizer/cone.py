"""Measured channelizing cones. Dimensions are in metres."""
from math import cos, pi, radians, sin
from mcity.blender.parts import Instance, base, direction, ground, site
from components.traffic_signs.panel.alphabet import legend


def turn(o,label,mat,profile):
    # A closed wall section revolved around Z, including its inside face.
    n = 56
    verts = [(r*cos(2*pi*j/n),r*sin(2*pi*j/n),h) for r,h in profile for j in range(n)]
    faces = []
    for i in range(len(profile)):
        a,b = n*i,n*((i+1)%len(profile))
        for j in range(n):
            k = (j+1)%n
            faces.append((a+j,a+k,b+k,b+j))
    o.add(label,mat,verts,faces)


def pad(o,material,z,w,h,bore,twist):
    # The orange moulding has a clipped corner, short bevels and a hollow
    # underside. The weighted rubber style has a deeper, rounder perimeter.
    n = 128
    rubber = material=='rubber'
    cut = 1.64 if rubber else (1.74 if w<.30 else 1.82)
    verts = []
    for half,height in ((w/2-.004,0),(w/2,.004),(w/2,h-.004),(w/2-.006,h),
                        (0,h),(0,0)):
        for j in range(n):
            a = 2*pi*j/n
            x,y = cos(a),sin(a)
            r = min(half/max(abs(x),abs(y)),cut*half/(abs(x)+abs(y))) if half else bore
            # Relief beneath each flat side between the corner contact pads.
            lift = 0
            if half and not rubber and height<.005:
                lift = .004*max(0,min(1,(.071-r*min(abs(x),abs(y)))/.018))
            verts.append((r*cos(a+twist),r*sin(a+twist),z+height+lift))
    faces = []
    for i in range(len(verts)//n):
        a,b = n*i,(n*(i+1))%len(verts)
        for j in range(n):
            k = (j+1)%n
            faces.append((a+j,a+k,b+k,b+j))
    o.add('foot',material,verts,faces)


# Nominal type, body height, foot width, lower and upper body radii (m).
# The 28-inch weighted cone beside the western stop line has two collars.
PROFILES = {
    'plain_27': (.672,.32,.094,.024),
    'plain_28': (.707,.353,.124,.028),
    'plain_27_wide': (.695,.356,.132,.028),
    'collared_18': (.463,.270,.094,.030),
    'weighted_18': (.447,.26,.092,.028),
    'weighted_28': (.687,.341,.132,.024),
    'plain_12': (.315,.205,.078,.026),
}


def cone(o,variant,twists,print_angles):
    height,width,r0,tip = PROFILES[variant]
    black = variant.startswith('weighted')
    foot = .022 if variant=='weighted_28' else .029 if black else .017
    bands = [] if variant.startswith('plain') else [(.219,.371)]
    if variant=='weighted_18':
        bands = [(.193,.340)]
    if variant=='weighted_28':
        bands = [(.286,.388),(.439,.587)]
    taper = (r0-tip)/(height-foot)
    def radius(h):
        return tip+(height-h)*taper
    for i,twist in enumerate(twists):
        z = i*.032
        pad(o,'rubber' if black else 'orange',z,width,foot,r0-.004,radians(twist))
        profile = [(r0+.012,foot),(r0+.005,foot+.003),(r0,foot+.011),
                   (radius(foot+.022),foot+.022),(radius(height-.011),height-.011),
                   (tip,height-.003),(tip-.001,height),(tip-.004,height),
                   (tip-.005,height-.003),(tip-.003,height-.014),
                   (r0-.004,foot+.003),(r0-.004,foot)]
        turn(o,'shell','orange',[(r,z+h) for r,h in profile])
        for lo,hi in bands:
            turn(o,'sleeve','white',[(radius(h)+d,z+h) for h,d in
                                      [(lo,.001),(hi,.001),(hi,0),(lo,0)]])
    for angle in print_angles:
        # Wrap the stencil around the taper with a constant offset from the wall.
        verts,_ = o.parts[o.path,'legend_mcity','sign_ink']
        start = len(verts)
        level = .13 if variant=='weighted_28' else .069
        legend(o,'MCITY',0,z+level,.025,'sign_ink',width=.105)
        def wrap(x,y,h):
            r = radius(h-z)+.0007+x
            a = y/radius(level)+angle
            return r*cos(a),r*sin(a),h
        verts[start:] = [wrap(*v) for v in verts[start:]]


def cones():
    for i,(x,y,bearing,variant,count,stamp,*offset) in enumerate(site['cones'],1):
        # The gore and barrier cones straddle the raised lane stripe.
        height = offset[0] if offset else 0
        o = Instance('cone',base((x,y),height),direction(bearing))
        o.obj['variant'] = variant
        o.obj['stack_count'] = count
        # The printed legend can be clocked differently from the square base.
        ink = site['cone_stamp_bearings'][str(i)] if stamp else []
        twists = site['cone_stack_turns_deg'].get(str(i),[0])
        assert len(twists)==count and twists[-1]==0
        cone(o,variant,twists,[radians(bearing-a) for a in ink])
        # Fit the upper shells independently of the ground contact on
        # sloping shoulders, nested stacks and the gravel repair.
        yaw = direction(bearing)
        c,s = cos(yaw),sin(yaw)
        dx,dy = site['cone_tip_offsets_m'].get(str(i),(0.,0.))
        height = PROFILES[variant][0]+.032*(count-1)
        def seat(u,v,z):
            dz = ground(x+c*u-s*v,y+s*u+c*v)-ground(x,y)
            t = max(0,z-.017)/(height-.017)
            return u+t*(c*dx+s*dy),v+t*(c*dy-s*dx),z+dz*max(0,1-z/.11)
        for verts,_ in o.parts.values():
            verts[:] = [seat(*pt) for pt in verts]
        o.finish()
