"""Short slipfitter from the pole cap to the shoebox head."""


def arm(o):
    path='street_lamp/arm'
    o.box('cleat','iron',(.087,0,9.194),(.064,.117,.20),path=path)
    o.box('arm','slate',(.261,0,9.217),(.335,.076,.094),path=path)
    o.rod('slipfitter','iron',(.326,0,9.22),(.461,0,9.22),.058,n=16,path=path)
    for z in (9.157,9.26):
        o.rod('bolt','zinc',(.094,0,z),(.136,0,z),.012,n=6,path=path)
