"""Buildings / swing gate: a tapered pipe leaf on a hinge post. Dimensions in metres."""
from mcity.blender.parts import Instance, Vector, angle, ground, site

UP = Vector((0,0,1))


def gates():
    # Each row: hinge and free end in plan, then the MAP Z of the post top, the free end
    # of the top rail, and the low rail at the hinge and at the free end. A fourth item gives
    # the stile of a leaf that hangs beside the post: x, y and the top rail there. "lock" adds the
    # small lock box at the free end.
    for a,b,(post,top,low,rise),*beside in site['gates']:
        foot = ground(*a)
        o = Instance('swing_gate',(*a,foot),angle(a,b))
        length = (Vector(b)-Vector(a)).length
        z = lambda v: v-foot
        head = beside[0][2] if beside else post-.07
        stile = o.local(Vector((*beside[0][:2],foot))) if beside else Vector((.14,0,0))

        def at(t,upper):
            u,v = (head,top) if upper else (low,rise)
            return Vector((stile.x+(length-stile.x)*t,stile.y*(1-t),z(u+(v-u)*t)))

        r = .0505 if beside else .057
        o.post('hinge_post','metal',0,0,-.25,z(post),r)
        o.post('cap','zinc',0,0,z(post),z(post)+.03,r+.005,r-.027)
        if beside:
            # A pressed clamp under the top rail holds the stile, whose foot turns in a sleeve.
            x,y = stile.xy
            mid = z(head)-.09
            o.post('hinge','zinc',0,0,mid-.04,mid+.04,.057)
            o.post('hinge','zinc',x,y,mid-.05,mid+.04,.03)
            o.beam('hinge_arm','zinc',(0,0,mid),(x,y,mid),.05,.076)
            for h in (-.02,.02):
                o.rod('bolt','zinc',(-.081,0,mid+h),(.081,0,mid+h),.009)
            for side in (-1,1):
                o.box('hinge_arm','zinc',(side*.069,0,mid),(.03,.03,.076))
            # A second clamp carries the sleeve.
            heel = z(low)-.1
            o.post('hinge','zinc',0,0,heel-.035,heel+.035,.057)
            o.beam('hinge_arm','zinc',(0,0,heel),(x,y,heel),.05,.06)
            o.post('stile','metal',x,y,z(low)-.15,z(head)+.05,.024)
            o.post('stile_cap','zinc',x,y,z(head)+.05,z(head)+.075,.028,.014)
            o.post('sleeve','zinc',x,y,z(low)-.16,z(low)-.045,.0305)
            tip = at(1,0)
            o.post('stile','metal',tip.x,tip.y,tip.z-.045,z(top)+.05,.0302)
            o.post('stile_cap','zinc',tip.x,tip.y,z(top)+.05,z(top)+.075,.034,.018)
            if 'lock' in beside:
                o.box('lock_box','zinc',(tip.x,0,z(top)-.18),(.075,.1,.105))
        else:
            for t,s in ((0,1),(0,0)):
                q = at(t,s)
                o.post('hinge','zinc',0,0,q.z-.06,q.z+.06,.075)
                o.rod('hinge_arm','zinc',(0,0,q.z),q,.028)
        for s in (0,1):
            o.rod('rail','metal',at(0,s),at(1,s),.03)
        for t in (.33,.665) if beside else (0,.33,.665,1):
            o.rod('picket','metal',at(t,0),at(t,1),.036 if t==0 else .024)
        o.rod('brace','metal',at(0,0),at(.33,1),.026)
        o.finish()
