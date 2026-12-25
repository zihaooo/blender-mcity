"""Benches of the town streets. Dimensions in metres."""



def bench(o):
    for i in range(6):
        o.box('slat','iron',(0,.181-i*.072,.396),(1.195,.058,.026))
    for i in range(5):
        o.box('back','iron',(0,-.207-.015*i,.448+.059*i),(1.195,.025,.047))
    for x in (-.558,.558):
        for y in (-.19,.19):
            o.post('leg','iron',x,y,0,.545,.018)
            o.post('shoe','iron',x,y,-.009,.014,.032,n=16)
        o.rod('arm','iron',(x,-.192,.545),(x,.199,.545),.019)
        o.rod('spine','iron',(x,-.19,.375),(x,-.275,.718),.021)
        o.box('tie','iron',(x,0,.37),(.039,.451,.039))
