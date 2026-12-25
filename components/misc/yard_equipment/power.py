"""Power supply of the yard: transformers on slabs and a rack with switch boxes. Dimensions in metres.

Heights in the rows are MAP heights, so that a wrong ground height does not move the equipment."""


def slab(o, z, x0, x1, y0, y1):
    """Concrete slab with its top at local height z; it reaches down into the soil."""
    o.box('pad','concrete',((x0+x1)/2,(y0+y1)/2,z-.2),(x1-x0,y1-y0,.4))


def cooler_transformer(o, top, width, front, tank, inset, height, tank_height, pad, fins=None):
    """Green transformer. The doors of the front case face local +X; the narrower tank stands behind it and is open at the foot.

    top: height of the slab. front, tank: depths of case and tank. inset: how much narrower the tank is on each side.
    pad: how far the slab reaches past the equipment at the front, the back and the sides. fins: low cooler behind the tank,
    with its depth, its two edges in local y, and its lower and upper edge above the slab."""
    paint = 'transformer_green'
    s = top-o.start.z
    x1 = (front+tank)/2
    xm,x0 = x1-front,-x1
    y = width/2
    slab(o,s,x0-pad[1],x1+pad[0],-y-pad[2],y+pad[2])
    o.box('case',paint,((xm+x1)/2,0,s+(height-.075)/2),(front,width,height-.075))
    o.box('lid',paint,((xm+x1)/2,0,s+height-.033),(front+.03,width+.03,.066))
    o.box('sill_seam','iron',((xm+x1)/2,0,s+.28),(front+.002,width+.002,.006))
    o.box('door_seam','iron',(x1,0,s+(height+.22)/2),(.004,.008,height-.37))
    for a in (-1,1):
        o.box('hinge_seam','iron',(x1-.045,a*y,s+(height+.22)/2),(.008,.003,height-.37))
    o.box('tank',paint,((x0+xm)/2,0,s+.035+(tank_height-.035)/2),(tank,width-2*inset,tank_height-.035))
    o.box('foot','iron',((x0+xm)/2,0,s+.0175),(tank-.06,width-2*inset-.06,.035))
    if fins:
        depth,a,b,low,high = fins
        o.box('cooler',paint,(x0-depth/2,(a+b)/2,s+(low+high)/2),(depth,b-a,high-low))
    # Signs and lock on the doors, as the November photos show them.
    for label,mat,a,h,w,t in (('notice','trim',.15,.18,.28,.18),('notice','trim',.16,.035,.18,.05),('plate','pale_yellow',.475,.178,.21,.045),
                              ('tag','trim',.78,.58,.12,.2),('plate','pale_yellow',.94,.64,.10,.10)):
        o.box(label,mat,(x1+(.018 if h<.066 else .002),y-a,s+height-h),(.004,w,t))
    o.box('lock','iron',(x1+.02,y-.86,s+height-.72),(.05,.06,.10))


def vent_transformer(o, bottom, width, depth, height, top, pad):
    """Dry transformer: a closed case on low feet, with air slots under the edge of its flat lid at the front and at the back.

    bottom: height of the lower edge of the case, top: height of the slab. pad as for the green transformer."""
    s,z = top-o.start.z,bottom-o.start.z
    slab(o,s,-depth/2-pad[1],depth/2+pad[0],-width/2-pad[2],width/2+pad[2])
    o.box('case','bollard_grey',(0,0,z+(height-.09)/2),(depth-.02,width,height-.09))
    o.box('lid','bollard_grey',(0,0,z+height-.045),(depth+.02,width+.012,.09))
    for a in (-1,1):
        o.box('air_slot','iron',(a*(depth/2-.009),0,z+height-.128),(.004,width-.06,.07))
        o.box('feet','iron',(a*(depth/2-.08),0,(s+z)/2),(.05,width-.12,z-s))


def switch_rack(o, length, foot, top, rails, boxes, pipes):
    """Two round posts with slotted rails and switch boxes. Local +X is the side with the doors, +Y points at the first post.

    foot, top: heights of the footings and of the posts. rails: first and last distance from the first post, and height.
    boxes: first and last distance, lower and upper edge, depth, and 1 for the light grey main box, which has a lid with a drip edge.
    pipes: distance, lower and upper end of each conduit between the ground and a box."""
    z = lambda h: h-o.start.z
    y = lambda a: length/2-a
    for a in (0,length):
        o.post('footing','concrete',0,y(a),z(foot)-.35,z(foot),.21,n=32)
        o.post('post','zinc',0,y(a),z(foot),z(top)-.03,.045,n=20)
        o.post('cap','zinc',0,y(a),z(top)-.03,z(top),.049,.038,20)
    for a,b,h in rails:
        o.box('rail','steel',(0,y((a+b)/2),z(h)),(.041,b-a,.041))
    for a,b,low,high,depth,lid in boxes:
        paint = 'bollard_grey' if lid else 'metal'
        o.box('box',paint,(.021+depth/2,y((a+b)/2),z((low+high)/2)),(depth,b-a,high-low))
        o.box('box_door',paint,(.021+depth+.008,y((a+b)/2),z((low+high)/2)),(.016,b-a-.02,high-low-.03))
        if lid:
            o.box('box_lid',paint,(.021+depth/2,y((a+b)/2),z(high)-.03),(depth+.05,b-a+.03,.06))
    for a,low,high in pipes:
        o.post('conduit','metal',.09,y(a),z(low),z(high),.024,n=12)
    o.smooth |= {'post','conduit'}


BUILD = {'vent_transformer':vent_transformer,'switch_rack':switch_rack}
