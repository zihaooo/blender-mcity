"""Traffic lights / pole. Dimensions in metres."""
from parts import Instance, Matrix, Vector, base, cos, direction, np, pi, sin, site


POLE = 'traffic_light/pole'
WIRE = 'traffic_light/wire'


def hardware(heads,supports,poles,position,top,heights,used):
    for k,ids in supports['arms']:
        a = poles[k].copy()
        a.z = max(position[i].z for i in ids)+.16
        end = max((position[i] for i in ids),key=lambda p:(p-a).length).copy()
        # Move the spar behind both door frames. Recess differs with bearing
        # and the pole base need not line up with the centre of the section.
        far=(end-a).xy.normalized()
        normal=Vector((-far.y,far.x))
        yaw=direction(next(h['facing_deg'] for h in heads if h['id']==ids[0]))
        if normal.dot(Vector((cos(yaw),sin(yaw))))<0:
            normal.negate()
        offsets=[(position[i]-a).xy for i in ids]
        slope=max((.29-normal.dot(q))/max(1,q.dot(far)) for q in offsets)
        end-=Vector((normal.x,normal.y,0))*max(0,slope)*(end-a).xy.length
        end.z = a.z+.09
        end += (end-a).normalized()*.48
        heights[k] = a.z+.65
        o = Instance('mast_arm',POLE,a)
        o.rod('arm','zinc',(0,0,0),end-a,.135,.064,16)
        o.rod('brace','metal',(0,0,-.6),(end-a)*.24,.045)
        axis=(end-a).normalized()
        o.rod('flange','metal',axis*.127,axis*.158,.225,n=12)
        for height in (-.165,.165):
            o.rod('stud','zinc',(.0,0,height),.182*axis+Vector((0,0,height)),.016,n=6)
        for i in ids:
            q = position[i]
            pt = a+(end-a)*((q-a).dot(end-a)/(end-a).length_squared)
            q=q-Vector((normal.x,normal.y,0))*.11
            o.rod('bracket','iron',pt-a,q-a,.047)
            t=(pt-a).length/(end-a).length
            o.rod('clamp','metal',pt-a-.045*axis,pt-a+.045*axis,.15-.071*t,n=16)
            o.post('stiffener','metal',*(q-a).xy,q.z-a.z-.46,q.z-a.z+.46,.025)
        o.finish()
        used.extend(ids)
    for a,ids in supports['mounted']:
        k = a if isinstance(a,str) else 'local_%02d'%ids[0]
        if k not in poles:
            poles[k] = base(a)
            heights[k] = max(top[i].z for i in ids)-.08
        o = Instance('bracket',POLE,poles[k])
        for i in ids:
            q = o.local(position[i])
            o.rod('mount','zinc',(0,0,q.z),q,.046)
        o.finish()
        used.extend(ids)
    assert sorted(used)==list(range(73))
    for k,p in poles.items():
        o = Instance('signal_pole',POLE,p)
        o.obj['support'] = k
        ht = heights[k]-p.z
        mast = k.startswith('mast')
        short = k.startswith('local')
        r = .16 if mast else .056 if short else .125
        mat = 'zinc' if mast or short else 'wood'
        o.post('shaft',mat,0,0,-.1,ht,r,r*.69,16)
        o.post('foot','plinth',0,0,-.18,.23,r*1.85,n=12)
        o.post('collar','metal',0,0,.22,.32,r*1.32)
        o.post('cap','metal',0,0,ht-.03,ht+.035,r*.79)
        if mast:
            o.post('plate','zinc',0,0,.23,.26,.261,n=16)
            for a in np.arange(8)*pi/4:
                o.post('anchor_nut','metal',.228*cos(a),.228*sin(a),.26,.307,.019,n=6)
        for post,anchor in site['guy_anchors']:
            if post!=k:
                continue
            start = o.local(base(anchor,.05))
            end = Vector((0,0,ht-.56))
            o.rod('guy','wire',start,end,.012,n=8,path=WIRE)
            o.rod('sleeve','yellow',start.lerp(end,.06),start.lerp(end,.48),.025,path=WIRE)
            o.rod('anchor','metal',start-Vector((0,0,.15)),start.lerp(end,.062),.034,path=WIRE)
        for post,bearing,z,words in site['mast_blades']:
            if post!=k:
                continue
            path = 'traffic_sign/guide'
            yaw = direction(bearing)
            along = Vector((-sin(yaw),cos(yaw),0))
            mid = along*.723+Vector((0,0,z))
            o.box('blade','street_green',mid,(.032,1.21,.272),Matrix.Rotation(yaw,3,'Z'),path)
            for side in (-1,1):
                pivot = mid+side*.022*Vector((cos(yaw),sin(yaw),0))
                text = o.text(words,pivot,.149,'white',path,side)
                text.rotation_euler.z += yaw
            for side in (-1,1):
                o.box('relay','zinc',(0,.179*side,3.16),(.241,.186,.391),path='misc')
                o.rod('conduit','slate',(.109,.124*side,.242),(.109,.124*side,3.04),.021,path='misc')
        o.finish()
