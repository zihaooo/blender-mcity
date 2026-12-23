"""Traffic signs / guide. Dimensions in metres."""
from parts import Instance, Matrix, Vector, angle, base, direction, pi, site


# Blade lengths measured on photographs resampled onto the plane of each blade.
LENGTH = {'State St':.61, 'Main St':.61, 'Wolverine Ave':.914, 'Carrier & Gable Dr':.914}


def blade(o,z,label,angle=0,blank_back=False,badge=True):
    # Freestanding street blades can have a plain galvanized back.
    rot = Matrix.Rotation(angle,3,'Z')
    w = LENGTH.get(label,.762)
    o.box('blade','street_green',(0,0,z),(.011,w,.231),rot)
    for side in (-1,1):
        if side<0 and blank_back:
            o.box('reverse','metal',rot @ Vector((-.009,0,z)),(.008,w,.231),rot)
            continue
        stem,_,suffix=label.rpartition(' ')
        # Street boards have a smaller suffix and Mcity badge at the left.
        parts = [('M',-.43*w,.097,'gold')] if badge else []
        parts += [(stem,(-.016 if badge else -.068)*w,.201,'white'),
                  (suffix,.406*w,.115,'white')]
        for text,y,size,colour in parts:
            t=o.text(text,rot @ Vector((side*.009,side*y,z)),size,colour,side=side)
            t.scale.x=min(.94,(.674*w)/(max(len(text),1)*size*.585))
            t.rotation_euler.z+=angle
    for h in (-.111,.111):
        o.box('hem','street_green',rot @ Vector((0,0,z+h)),(.018,w,.01),rot)


def street_names():
    for x,y,az,z,label,*cross in site['street_names']:
        o = Instance('street_name','traffic_sign/guide',base((x,y)),direction(az))
        from components.traffic_signs.post.support import mount
        mount(o,z-.118)
        o.box('clamp','zinc',(0,0,z-.126),(.043,.19,.032),path='traffic_sign/post')
        blade(o,z,label,blank_back=(label=='Liberty St' and (not cross or cross==['parallel_parking'])),
              badge=label!='Liberty St')
        if cross==['parallel_parking']:
            o.post('parking_post','metal',0,0,z-.13,z+.698,.03,n=8,path='traffic_sign/post')
            turn = Matrix.Rotation(-pi/2,3,'Z')   # the plate stands square to the blade
            for dx,m,w,h in [(.036,'street_green',.305,.457),(.049,'white',.288,.44)]:
                o.box('parking',m,turn @ Vector((dx,0,z+.414)),(.014,w,h),turn,'traffic_sign/regulatory')
            for j,line in enumerate(('PARALLEL','PARKING','ONLY')):
                text = o.text(line,turn @ Vector((.06,0,z+.522-.108*j)),
                              .049,'street_green','traffic_sign/regulatory')
                text.rotation_euler.z -= pi/2
        elif cross:
            o.post('clip','zinc',0,0,z+.1,z+.15,.035)
            blade(o,z+.25,cross[0],pi/2,badge=False)
        o.finish()
