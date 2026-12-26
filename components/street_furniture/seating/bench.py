"""Wrought-iron bench of the town street. Dimensions in metres.

Read on photos of November from 5 to 10 m, unrolled onto the end frames and onto the middle strap; July shows the same bench,
moved by half a metre. Local +Y is the front, heights count from the walk."""
from components.shared.curves import smooth
from components.street_furniture.ironwork import bar, spaced

END, HALF = .559, .601          # end frames and tips of the slats, from the middle
SLATS = 17                      # ten in the back, seven in the seat
BACK = [(-.300,.797),(-.284,.792),(-.267,.765),(-.250,.700),(-.235,.620),(-.222,.540)]
LEG = [*BACK,(-.205,.450),(-.185,.370),(-.168,.290),(-.160,.200),(-.163,.130),(-.178,.075),(-.205,.035),(-.245,.012),(-.295,.004)]
# The seat has sagged: in the middle it lies up to 5 cm lower than at the end frames.
SEAT = [(-.205,.450),(-.190,.420),(-.165,.392),(-.130,.376),(-.080,.371),(0,.378),(.080,.392),(.140,.402),(.190,.402),(.222,.388),(.240,.362)]
MIDDLE = [*BACK,(-.212,.470),(-.190,.415),(-.155,.375),(-.100,.352),(-.030,.343),(.080,.345),(.170,.348),(.205,.342),(.226,.328),(.240,.310)]
# Arm rest, rolled up at its front end.
ARM = [(-.224,.565),(-.205,.549),(-.170,.527),(-.120,.508),(-.060,.503),(0,.512),(.050,.532),(.100,.549),(.145,.548),(.185,.526),(.205,.490),
       (.197,.452),(.168,.425),(.130,.422),(.098,.445),(.085,.482),(.100,.517),(.135,.527),(.163,.507),(.158,.477),(.137,.470),(.130,.488)]
FRONT = [(.125,.411),(.165,.407),(.200,.396),(.224,.375),(.237,.340),(.234,.290),(.219,.222),(.196,.152),(.179,.100),(.175,.055),(.185,.025),
         (.210,.009),(.245,.004),(.285,.006)]
ARCH = [(-.162,.055),(-.100,.078),(-.030,.089),(.030,.087),(.090,.072),(.140,.052),(.176,.033)]


def bench(o):
    def strap(label, x, line, width, thick, n=3):
        bar(o,label,'iron',smooth([(x,y,z) for y,z in line],n),(1,0,0),width,thick)

    for s in (-1,1):
        strap('leg',s*END,LEG,.033,.008)
        strap('leg',s*END,FRONT,.033,.008)
        strap('seat_strap',s*END,SEAT,.033,.006)
        strap('arm',s*END,ARM,.030,.007)
        strap('stretcher',s*END,ARCH,.022,.006)
        bar(o,'brace','iron',[(s*END,-.010,.092),(s*.012,-.015,.334)],(0,1,0),.018,.007)
    strap('spine',0,MIDDLE,.023,.006)
    side = spaced([(0,*p) for p in smooth_line([*BACK,*SEAT])],SLATS)
    middle = spaced([(0,*p) for p in smooth_line(MIDDLE)],SLATS)
    for (p,a),(q,b) in zip(side,middle,strict=True):
        # Slats lie on the front and on the top of the straps.
        up = (1,0,0)
        path,across = [],[]
        for x,k in ((-HALF,0),(-END,0),(-.30,.52),(-.12,.88),(0,1),(.12,.88),(.30,.52),(END,0),(HALF,0)):
            t = (a*(1-k)+b*k).normalized()
            n = t.cross(type(t)(up))
            path.append(p*(1-k)+q*k-n*.0065+type(t)((x,0,0)))
            across.append(t)
        bar(o,'slat','iron',path,across,.015,.006)


def smooth_line(points):
    return [(p.y,p.z) for p in smooth([(0,*p) for p in points],3)]
