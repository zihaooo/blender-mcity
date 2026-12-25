"""Emergency call posts. Dimensions in metres."""
from components.shared.panel.alphabet import legend


def call_post(o, top, slab=None):
    """Emergency post with the word on its front and the call panel in a niche on its right side. top: MAP height of the black
    part, below the clear cap with the blue lamp. Sizes from six November views of the one at the yard gate; the other is the same.
    slab: rear edge, front edge and half width of a concrete slab flush with the lawn, from the middle of the post."""
    if slab:
        back,front,half = slab
        o.box('slab','concrete',((back+front)/2,0,-.09),(front-back,2*half,.21))
    d,w,niche = .239,.249,.045
    v = top-o.start.z
    side = [(-w/2,-.25),(w/2,-.25),(w/2,v-.915),(w/2-niche,v-.885),(w/2-niche,v-.559),(w/2,v-.559),(w/2,v),(-w/2,v)]
    n = len(side)
    o.add('tower','iron',[(x,y,z) for x in (d/2,-d/2) for y,z in side],
          [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    wall = w/2-niche
    o.box('panel','metal',(0,wall+.002,v-.73),(d-.04,.004,.29))
    o.box('notice','white',(.05,wall+.005,v-.81),(.06,.003,.085))
    o.rod('button','flasher_red',(-.045,wall+.003,v-.825),(-.045,wall+.02,v-.825),.022,n=16)
    for i,letter in enumerate('EMERGENCY'):
        legend(o,letter,d/2+.001,v-.150-.1127*i,.0885,'trim',width=.1,y=-.023)
    o.post('lamp','wrap',0,0,v,v+.115,.081,.079,24)
    o.post('lamp','wrap',0,0,v+.115,v+.143,.079,.058,24)
    # Thick clear cover, open below: its outer and its inner faces.
    for inset in (0,.012):
        o.box('cap','clear',(0,0,v+.084-inset/2),(d-2*inset,w-.004-2*inset,.168-inset))
