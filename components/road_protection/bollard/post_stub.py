"""Stub of a fluted lantern post without its head. Dimensions in metres."""
from components.shared.turned import turned
from mcity.blender.parts import Instance, base, site

HEIGHT = .432      # top above the gravel


def post_stubs():
    """Rows of site.json: x, y at the foot, MAP height of the top, lean to the east and to the north in metres per metre of height.

    Outline from ten July and thirteen November views: fluted shaft of 8 cm up to .343, on it a plain neck that widens downwards."""
    for x,y,top,*lean in site['post_stubs']:
        o = Instance('post_stub',base((x,y)))
        z = top-HEIGHT-o.start.z
        def part(label,profile,**more):
            turned(o,label,'wire',[(z+h,r) for h,r in profile],z,lean,**more)
        # Sixteen flat ribs with a shallow groove between them.
        part('shaft',[(-.25,.0395),(.339,.0395),(.343,.037)],ribs=[1.,1.,.945]*16)
        part('flange',[(-.25,.054),(.006,.054),(.015,.051),(.028,.041)])
        part('neck',[(.340,.0315),(.352,.0310),(.366,.0285),(.392,.0272),(.418,.0265),(.426,.0245),(.432,.0200)])
        o.finish()
