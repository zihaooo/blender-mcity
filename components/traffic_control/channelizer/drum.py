"""Site drum families with moulded grips, stepped walls and tyre rings."""
from math import cos, pi, sin
from mcity.blender.parts import Instance, Matrix, base, direction, ground, site
from components.shared.panel.model import fillet, panel
from .cone import turn


def handle(o,style,deck,ribbed):
    # Open hand slot and two barricade-light mounting holes.
    if style in ('arch','wide'):
        span = 1.355 if style=='wide' else 1.
        def arch(w,h,sag):
            return [(w*t,h-sag*t*t) for t in (i/12 for i in range(-12,13))]
        contour = [(-.148,-.027),(-.148,.053),*arch(.139,.106,.044),
                   (.148,.053),(.148,-.027)]
        slot = [(-.071,.027),(-.071,.057),*arch(.064,.077,.011),
                (.071,.057),(.071,.027)]
        # The narrow arch is also lower. The edge-on profile at g01529/2
        # and both front views g05260/2 and g00169/2 give the same rise.
        rise = .094/.106 if style=='arch' else 1.
        contour = [(y*span,z*rise) for y,z in contour]
        slot = [(y*span,z*rise) for y,z in slot]
    else:
        span = .98
        contour = fillet([(-.174,-.019),(-.135,.066),(.135,.066),(.174,-.019)],.016)
        slot = fillet([(-.095,.014),(-.087,.047),(.087,.047),(.095,.014)],.011)
        if ribbed:
            contour = fillet([(-.181,-.015),(-.116,.057),(-.073,.069),
                              (.073,.069),(.116,.057),(.181,-.015)],.016)
            slot = fillet([(-.085,.012),(-.069,.045),(.069,.045),(.085,.012)],.011)
    holes = [slot]
    for y in (-.112*span,.112*span):
        holes.append([(y+.009*cos(i*pi/10),.038+.009*sin(i*pi/10)) for i in range(20)])
    panel(o,'grip','work_orange',-.019,deck,contour,depth=.038,holes=holes)


def drum(o,style,outer_radius,ribbed,measurements):
    lower,upper,top,bottom_radius,top_radius = (mm*.001 for mm in measurements)
    flat = style=='flat'
    # Cut tyre around the foot: from a thin rim on the ground the sidewall rises, first gently and then steeply, to a round bead
    # 8 cm high. The bead stands 2 to 3 cm off the shell (dark gap in fns g04770/3, g02549/2, g00352/2, g01824/2, g01249/3).
    rim = [(-.012,0),(-.003,.003),(0,.009),(-.002,.015),(-.01,.02),(-.05,.03)]
    bead = [(.352,.045),(.332,.057),(.316,.071),(.305,.08),(.297,.083),(.288,.081),(.28,.073),(.277,.055),(.276,.024),(.25,.018),(.25,.008),(.31,.004)]
    turn(o,'tyre','rubber',[(outer_radius+r,h) for r,h in rim]+bead)
    o.post('foot','work_orange',0,0,.017,.089,.244,.249,n=64)
    if flat:
        # A flared shoe emerges from the tyre on the flat-handle drums.
        # Its rim and tapered return are visible in g01751/1 and g03476/2.
        turn(o,'foot','work_orange',[(.247,.065),(.264,.067),(.269,.072),
                                    (.269,.094),(.267,.101),(.255,.112),(.247,.113)])
        if ribbed:
            # The tall narrow-band shell on the pad has radial ribs.
            for j in range(24):
                a = j*pi/12
                o.rod('key','work_orange',(.269*cos(a),.269*sin(a),.07),
                      (.258*cos(a),.258*sin(a),.113),.006,.004,n=8)
    else:
        # Four upright ribs around the foot, half way between the ends of the grip and its faces (drums 1, 3, 10 and 14).
        for j in range(4):
            a = pi/4+j*pi/2
            o.box('key','work_orange',(.249*cos(a),.249*sin(a),.13),(.026,.022,.14),Matrix.Rotation(a,3,'Z'))
    # Mould parting lines sit farther outboard of the narrow white
    # tape on the flat handles. The tall ribbed drum has only one
    # pronounced hoop below each collar.
    width = .102 if flat else .1524
    margin = .088 if flat else .084
    levels = [.073,lower-margin,lower+margin,upper-margin,upper+margin,top]
    assert all(b>a for a,b in zip(levels,levels[1:]))
    for i,(lo,hi) in enumerate(zip(levels,levels[1:])):
        r = bottom_radius+(top_radius-bottom_radius)*i/4
        o.post('shell','work_orange',0,0,lo,hi,r,r-.004,n=64)
        if i in (1,3):
            z = (hi+lo-width)*.5
            def edge(h):
                return r-.004*(h-lo)/(hi-lo)
            turn(o,'sleeve','white',[(edge(h)+dr,h) for h,dr in
                                      ((z,.001),(z+width,.001),(z+width,-.001),(z,-.001))])
        if i and (not ribbed or i%2):
            lip = .009 if flat else .005
            turn(o,'bead','work_orange',[(r-.003,lo-.009),(r+.004,lo-.008),
                                         (r+lip,lo-.003),(r+lip,lo+.002),
                                         (r+.003,lo+.007),(r-.003,lo+.008)])
    r = top_radius
    turn(o,'shoulder','work_orange',[(r-.012,top-.009),(r,top-.008),
                                     (r+.001,top),(r-.002,top+.009),
                                     (r-.009,top+.014),(r-.012,top+.014)])
    o.post('crown','work_orange',0,0,top,top+.014,r-.005,r-.009,n=64)
    o.post('crown','work_orange',0,0,top+.014,top+.046,r-.009,.092,n=64)
    handle(o,style,top+.032,ribbed)


def drums():
    rows = zip(site['drums'],site['drum_handles'],strict=True)
    for i,(xy,(bearing,style)) in enumerate(rows,1):
        # The gutter under drum 5 is up to 3.4 mm above the smoothed grade.
        offset = site['drum_contact_offsets_m'].get(str(i),0.)
        o = Instance('drum',base(xy,offset),direction(bearing))
        o.obj['variant'] = style
        short = i in site['drum_short_shells']
        assert not short or style=='flat'
        o.obj['short_shell'] = short
        outer = site['drum_tyre_radius_m'][i-1]
        ribbed = style=='flat' and not short
        profile = site['drum_profiles_mm'][i-1]
        o.obj['mould'] = 'ribbed' if ribbed else 'flared' if short else style
        o.obj['profile_mm'] = profile
        drum(o,style,outer,ribbed,profile)
        # The second drum at the crossing has a narrower support below
        # the raised tyre, visible from both sides in g03476/2 and g03489/5.
        rise = site['drum_raised_base_m'].get(str(i),0.)
        if rise:
            for verts,_ in o.parts.values():
                verts[:] = [(u,v,z+rise) for u,v,z in verts]
            # A second cut sidewall with the contact patch inset from
            # the rim. It meets the upper ring at its bead.
            turn(o,'support','rubber',[(.235,.008),(outer-.076,0),(outer-.041,.003),
                                       (outer-.022,rise*.64),(outer-.017,rise+.003),
                                       (outer-.038,rise+.013),(.266,rise+.039),(.235,rise+.028)])
        # Seat the outer edge of the cut tyre on the local crown.
        c,s = cos(direction(bearing)),sin(direction(bearing))
        x,y = xy
        # Top centre displacement relative to the foot, in MAP axes.
        dx,dy = site['drum_axis_offsets_m'].get(str(i),(0.,0.))
        for verts,_ in o.parts.values():
            for j,(u,v,z) in enumerate(verts):
                t = max(0,(z-rise-.075)/(profile[2]*.001-.075))
                verts[j] = (u+t*(c*dx+s*dy),v+t*(c*dy-s*dx),z)
        # Offset the ballast without translating the orange moulding.
        tx,ty = site['drum_tyre_offsets_m'].get(str(i),(0.,0.))
        for label in ('tyre','support') if rise else ('tyre',):
            rubber,_ = o.parts[o.path,label,'rubber']
            rubber[:] = [(u+c*tx+s*ty,v+c*ty-s*tx,z) for u,v,z in rubber]
        rim,_ = o.parts[o.path,'support' if rise else 'tyre','rubber']
        # The rim of drum 5 lies on the curb behind it: bearing of the lifted side, and by how much.
        side,tilt = site['drum_rim_lift'].get(str(i),(0,0))
        side = direction(side)-direction(bearing)
        def seat(u,v,z):
            dz = ground(x+c*u-s*v,y+s*u+c*v)-ground(x,y)
            if rise:
                return u,v,z+dz*max(0,1-z/rise)
            out = min(1,max(0,((u*u+v*v)**.5-.277)/(outer-.29)))
            return u,v,z+dz*min(1,out*4)+tilt*out*max(0,(u*cos(side)+v*sin(side))/outer-.25)/.75
        rim[:] = [seat(*pt) for pt in rim]
        o.smooth |= {'tyre','support','foot','shell','sleeve','bead','shoulder','crown'}
        o.finish()
