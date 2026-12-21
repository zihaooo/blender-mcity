"""Misc / utility pole. Dimensions in metres."""
from parts import Instance, base, direction, site


def poles():
    for x,y,az,height,style in site['utility_poles']:
        o = Instance('utility_pole','misc',base((x,y)),direction(az))
        o.post('shaft','wood',0,0,-.18,height,.158,.103,16)
        if style=='camera':
            o.box('cabinet','zinc',(.271,0,1.86),(.284,.532,.77))
            o.rod('gooseneck','metal',(.10,0,3.51),(.74,0,3.51),.038)
            o.post('drop','metal',.74,0,3.28,3.53,.034)
            o.post('camera','trim',.74,0,3.12,3.29,.12,.055)
            o.post('dome','slate',.74,0,3.01,3.12,.066,.113)
            o.box('sensor','metal',(.167,0,5.51),(.16,.22,.16))
        if style=='antenna':
            o.post('conduit','slate',.149,0,.08,height-.28,.027)
            for side in (-1,1):
                o.beam('support','metal',(0,0,height-.46),(0,side*.405,height-.46),.049)
                o.box('antenna','aluminium',(0,side*.409,height-.298),(.098,.112,.54))
            o.box('radio','trim',(.194,0,height-.776),(.187,.26,.517))
            o.post('whip','slate',.195,0,height-.56,height+.13,.013)
        o.finish()
