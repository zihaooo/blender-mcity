"""Backgrounds / tree line. Dimensions in metres."""
from parts import Instance, base


def bands(plan):
    from components.vegetation.tree.model import crown
    for strip in plan['bands']:
        o = Instance('tree_line','background',base(strip[0][:2]))
        for i,(x,y,h,_) in enumerate(strip):
            u,v,w = o.local(base((x,y)))
            crown(o,u,v,w+h*.44,min(5.4,h*.58),h*.57,['pine','hedge','leaf','hedge'][i%4],8)
        o.finish()
