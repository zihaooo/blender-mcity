"""Sand barrel arrays at the two ends of the north highway median."""
from math import cos, pi, radians, sin
from parts import Instance, base, site


# Every coloured barrel is the same yellow plastic; the pale ones are white.
TONE = {'gold':'barrel_yellow','yellow':'barrel_yellow','cream':'trim'}


def impact_barrels():
    for row,yaw in zip(site['crash_barrels'],site['crash_lid_yaw_deg'],strict=True):
        x,y,color,*option = row
        color = TONE.get(color,color)
        o = Instance('impact_barrel','traffic_sign/channelizer',base((x,y)))
        tall = bool(option)
        o.obj['variant'] = 'tall' if tall else 'stepped'
        # The back two drums have a full-height straight taper. Forward
        # drums have a shoulder between the smaller foot and the upper tub.
        h = (1.12 if tall else .866) if y<240 else (1.025 if tall else .792)
        if tall:
            o.post('tub',color,0,0,0,h,.342,.382,n=64)
        else:
            o.post('foot',color,0,0,0,.303,.288,.313,n=64)
            o.post('step',color,0,0,.303,.347,.313,.347,n=64)
            o.post('tub',color,0,0,.347,h,.347,.383,n=64)
        for i in range(4):
            a = i*pi/2
            r = .342 if tall else .289
            o.post('toe',color,r*cos(a),r*sin(a),.001,.096,.023,n=12)
        o.post('lip','rubber',0,0,h-.029,h+.018,.407,.402,n=64)
        # The conical lid turns independently of the toes. The heavier
        # ribs extend to the lip, the narrow ribs stop inside the rim.
        rise = .123 if y<240 else .144
        o.post('cover','slate',0,0,h+.018,h+rise,.397,.029,n=64)
        o.post('cap','rubber',0,0,h+rise,h+rise+.012,.032,.029,n=32)
        o.obj['lid_yaw_deg'] = yaw
        for j in range(12):
            a = radians(yaw)+j*pi/6
            u,v = cos(a),sin(a)
            r,width = (.328,.009) if j%2 else (.398,.019)
            end = rise+(.018-rise)*(r-.029)/(.397-.029)
            o.beam('spoke','rubber',(.029*u,.029*v,h+rise+.004),
                   (r*u,r*v,h+end+.004),width,width)
        o.finish()
