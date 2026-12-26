"""Flexible work-zone signs on independent, hinged stands."""
from math import radians, sqrt
from mcity.blender.parts import Instance, Matrix, Vector, base, direction, site
from components.shared.panel.model import INK, fillet, panel
from components.traffic_control.channelizer.sandbag import sandbag
from .stand import POST, folding_stand, support
from .symbols import instruction


def sheet(o,z,size,kind,roll,pitch):
    radius = size/sqrt(2)
    def outline(inset):
        r = radius-inset*sqrt(2)
        return fillet([(-r,0),(0,-r),(r,0),(0,r)],.014)
    # The reverse is silver. Narrow red braces extend into the corner pockets.
    panel(o,'back','zinc',.041,z,outline(0),depth=.002)
    panel(o,'face','work_orange',.043,z,outline(0))
    ink = .043+INK
    panel(o,'border','sign_ink',ink,z,outline(.022),holes=[outline(.047)])
    offset = site['work_print_offsets'].get(o.obj.name,(0,0))
    instruction(o,ink,z,radius*2,kind,offset)
    o.box('crossbar','oxide',(.035,0,z),(.012,2*radius-.063,.037),path=POST)
    o.box('rib','oxide',(.017,0,z),(.024,.039,2*radius-.059),path=POST)
    o.rod('hub','iron',(-.006,0,z),(.005,0,z),.028,n=20,path=POST)
    for i in range(4):
        rot = Matrix.Rotation(i*1.57079632679,3,'X')
        p = rot @ Vector((.021,0,radius-.052))
        o.box('pocket','oxide',(p.x,p.y,z+p.z),(.042,.049,.052),rot,POST)
        o.rod('stud','zinc',(ink,p.y,z+p.z),(ink+.004,p.y,z+p.z),.009,n=16)
    # Rotate the complete printed assembly. Keep the local meshes linked across
    # stands even when the mast and the sheet lean in different directions.
    rot = Matrix.Rotation(radians(roll),3,'X') @ Matrix.Rotation(radians(pitch),3,'Y')
    center = Vector((.043,0,z))
    shift = center-rot @ center
    o.finish(rot)
    for child in o.obj.children:
        child.location += shift
    return rot @ Vector((-.014,0,z-.18))+shift


def work_zone():
    for row,hardware in zip(site['work_signs'],site['work_stands'],strict=True):
        x,y,az,kind,z,size,roll,pitch = row
        o = Instance('construction_'+kind,base((x,y)),direction(az))
        o.obj['variant'] = kind
        if kind=='stand':
            joint = Vector((0,0,.76))
        else:
            joint = sheet(o,z,size,kind,roll,pitch)
        # Rail reach and half angle come from multiple views of the four tips.
        dx,dy,length,angle,half_angle,bags = hardware
        pivot,rails = folding_stand(o,(dx,dy),length,radians(angle),radians(half_angle))
        support(o,kind,pivot,joint)
        o.finish()
        # Bags: make, MAP place of the seam, compass bearing from there to the knot.
        for make,u,v,bearing in bags:
            sandbag(o,make,o.local(base((u,v))),direction(bearing)-o.obj.rotation_euler.z,rails=rails)
