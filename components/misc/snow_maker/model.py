"""Misc / snow maker. Dimensions in metres."""
from mcity.blender.parts import Instance, Vector, base, cos, direction, np, pi, sin, site


def snow_maker():
    # Portable fan snow maker on a wheeled frame beside the test intersection.
    x,y,az = site['snow_maker']
    o = Instance('snow_maker',base((x,y)),direction(az))
    o.box('frame','metal',(-.06,0,.38),(1.61,1.08,.117))
    o.box('drive','slate',(0,0,.716),(.978,.875,.55))
    o.post('turntable','iron',0,0,.983,1.106,.395,n=20)
    for side in (-1,1):
        o.rod('tire','rubber',(.03,side*.484,.316),(.03,side*.678,.316),.321,n=20)
        o.rod('hub','zinc',(.03,side*.677,.316),(.03,side*.71,.316),.19,n=16)
        o.beam('fork','metal',(0,side*.386,.978),(0,side*.593,1.86),.096)
        o.rod('pivot','slate',(0,side*.398,1.86),(0,side*.645,1.86),.123)
        o.beam('tow_bar','metal',(-.78,side*.501,.395),(-1.633,0,.345),.084)
        o.post('jack','zinc',.699,side*.466,0,.714,.045)
        o.post('pad','metal',.699,side*.466,0,.036,.106)
    o.post('caster','metal',-1.55,0,.12,.583,.041)
    o.rod('wheel','iron',(-1.55,-.049,.123),(-1.55,.049,.123),.123)
    axis = Vector((.766,0,.643))
    center = Vector((0,0,1.86))
    for a,b,r,s,mat,label in [(-.707,-.59,.552,.576,'zinc','grille'),
                              (-.59,.59,.575,.512,'barrel_yellow','shroud'),
                              (.59,.671,.524,.524,'trim','rim'),
                              (.671,.684,.444,.444,'iron','fan'),
                              (.684,.742,.131,.073,'metal','hub')]:
        o.rod(label,mat,center+a*axis,center+b*axis,r,s,32)
    for i in range(16):
        v = Vector((-.643*np.cos(i*pi/8),np.sin(i*pi/8),.766*np.cos(i*pi/8)))
        p = center+.688*axis
        o.rod('guard','slate',p+.12*v,p+.46*v,.009,n=6)
        p += .476*v
        o.rod('nozzle','zinc',p-.025*axis,p+.026*axis,.022,n=8)
    for radius in (.174,.28,.39):
        ring=[center+axis*.704+radius*Vector((-.643*cos(t),sin(t),.766*cos(t))) for t in np.linspace(0,2*pi,33)]
        for a,b in zip(ring,ring[1:]):
            o.rod('screen','zinc',a,b,.005,n=6)
    o.finish()
