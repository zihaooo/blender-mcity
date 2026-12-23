"""Buildings / swing gate: a tapered pipe leaf on a hinge post. Dimensions in metres."""
from parts import Instance, Vector, angle, ground, site

UP = Vector((0,0,1))


def gates():
    # Each row: hinge and free end in plan, then the MAP Z of the post top, the free end
    # of the top rail, and the low rail at the hinge and at the free end.
    for a,b,(post,top,low,rise) in site['gates']:
        foot = ground(*a)
        o = Instance('swing_gate','building',(*a,foot),angle(a,b))
        length = (Vector(b)-Vector(a)).length
        z = lambda v: v-foot
        head = post-.07

        def at(t,upper):
            u,v = (head,top) if upper else (low,rise)
            return Vector((.14+(length-.14)*t,0,z(u+(v-u)*t)))

        o.post('hinge_post','metal',0,0,-.25,z(post),.057)
        o.post('cap','zinc',0,0,z(post),z(post)+.03,.062,.03)
        for t,s in ((0,1),(0,0)):
            q = at(t,s)
            o.post('hinge','zinc',0,0,q.z-.06,q.z+.06,.075)
            o.rod('hinge_arm','zinc',(0,0,q.z),q,.028)
        for s in (0,1):
            o.rod('rail','metal',at(0,s),at(1,s),.03)
        for t in (0,.33,.665,1):
            o.rod('picket','metal',at(t,0),at(t,1),.036 if t==0 else .024)
        o.rod('brace','metal',at(0,0),at(.33,1),.026)
        o.finish()
