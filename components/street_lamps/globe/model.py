"""Street lamps / globe. Dimensions in metres."""
from parts import Instance, base, cos, np, pi, sin, site


def globes():
    for x,y in site['globes']:
        o = Instance('globe','street_lamp/pole',base((x,y)))
        for z1,z2,r,s in [(-.08,.28,.189,.177),(.28,.98,.129,.093),(.98,3.14,.075,.057),
                           (3.14,3.31,.06,.154)]:
            o.post('cast_iron','iron',0,0,z1,z2,r,s,16)
        path='street_lamp/luminaire'
        for i in range(8):
            a=i*pi/4
            o.rod('flute','iron',(.124*cos(a),.124*sin(a),.292),(.091*cos(a),.091*sin(a),.962),.012)
        for k in range(12):
            a,b=pi*(k/12-.5),pi*((k+1)/12-.5)
            o.post('globe','trim',0,0,3.582+.248*sin(a),3.582+.248*sin(b),
                   max(.002,.24*cos(a)),max(.002,.24*cos(b)),24,path)
        o.post('belt','iron',0,0,3.65,3.69,.257,n=24,path=path)
        o.post('finial','iron',0,0,3.821,3.914,.039,.021,path=path)
        for a in np.arange(4)*pi/2:
            o.rod('rib','iron',(.10*cos(a),.10*sin(a),3.25),(.243*cos(a),.243*sin(a),3.675),.015,path=path)
        for h in (2.01,2.97):
            o.rod('staff','iron',(0,0,h),(.605,0,h),.019,path='street_lamp/arm')
        o.box('banner','navy',(.32,0,2.49),(.446,.012,.96),path='misc')
        for side in (-1,1):
            for label,h,size,mat in [('M',2.647,.398,'logo'),('city',2.394,.207,'white')]:
                word=o.text(label,(.32,side*.011,h),size,mat,'misc')
                word.rotation_euler.z=pi if side==1 else 0
            o.box('rule','trim',(.32,side*.008,2.25),(.358,.003,.008),path='misc')
        o.finish()
