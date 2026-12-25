"""Traffic signs / guide. Dimensions in metres."""
from mcity.blender.parts import Instance, Matrix, Vector, angle, base, cos, direction, pi, sin, site
from components.traffic_control.sign.guide.lettering import letters
from components.shared.panel.alphabet import legend
from components.shared.panel.model import IN, INK, panel, rectangle
from components.traffic_control.sign.post.support import bolted, mount

HEIGHT = 9*IN
CAP,SUFFIX = 5*IN,2.5*IN      # height of the capitals, and of those of the small last word
# Lettering of the blades, read from photographs resampled onto the plane of each blade.
# length, words of (centre, width) per letter, then the arrow and the shifts of
# the words on the back. The arrow points up to the outer end on both faces.
LAYOUT = {
    'SB State St': (.762,[('SB',(-.345,.071),(-.259,.072)),
        ('State',(-.152,.071),(-.076,.045),(-.006,.059),(.064,.043),(.134,.060)),('St',(.216,.034),(.252,.019))],
        .325,-.340,(.084,.120,.106)),
    'NB State St': (.762,[('NB',(-.306,.069),(-.224,.069)),
        ('State',(-.119,.067),(-.050,.043),(.016,.057),(.078,.043),(.142,.057)),('St',(.214,.033),(.246,.018))],
        .327,-.322,(.071,.074,.070)),
    'Wolverine Ave': (.914,[('Wolverine',(-.374,.089),(-.286,.059),(-.236,.021),(-.180,.060),(-.107,.057),(-.042,.045),
        (.004,.021),(.055,.056),(.125,.057)),('Ave',(.222,.043),(.270,.036),(.312,.035))],
        .399,-.385,(.085,.090)),
    'Pontiac Tr': (.762,[('Pontiac',(-.315,.074),(-.232,.062),(-.156,.060),(-.089,.045),(-.039,.021),(.018,.061),(.094,.061)),
        ('Tr',(.189,.036),(.222,.024))],.311,-.304,(.105,.101)),
    'Pontiac Tr/plain': (.762,[('Pontiac',(-.256,.074),(-.173,.062),(-.097,.060),(-.030,.045),(.020,.021),(.077,.061),(.153,.061)),
        ('Tr',(.248,.036),(.281,.024))]),
    'Liberty St': (.762,[('Liberty',(-.258,.066),(-.200,.020),(-.145,.059),(-.068,.060),(0,.045),(.063,.045),(.140,.070)),
        ('St',(.253,.036),(.288,.019))]),
    'State St': (.610,[('State',(-.200,.069),(-.131,.045),(-.064,.061),(.004,.045),(.074,.064)),('St',(.164,.036),(.202,.021))]),
    'Main St': (.610,[('Main',(-.168,.084),(-.080,.059),(-.025,.021),(.029,.058)),('St',(.149,.036),(.188,.020))]),
    'Carrier & Gable Dr': (.914,[('Carrier',(-.392,.055),(-.330,.049),(-.276,.039),(-.227,.040),(-.187,.019),(-.142,.052),(-.088,.040)),
        ('&',(.006,.073)),('Gable',(.106,.057),(.170,.049),(.230,.048),(.275,.019),(.321,.049)),('Dr',(.386,.030),(.415,.018))]),
    'Spence Rd': (.762,[('Spence',(-.264,.073),(-.181,.062),(-.106,.063),(-.028,.058),(.048,.062),(.123,.063)),
        ('Rd',(.212,.039),(.254,.033))]),
}


def inscription(o,x,z,label,side,rot,seat=(0,0,0)):
    """seat: shift of the lettering to the right and up in metres and its turn in degrees, as the film lies on this blade."""
    words,*arrow = LAYOUT[label][1:]
    low = -CAP/2+(0 if arrow else .005)
    flip = side<0 and bool(arrow)
    right,up,turn = seat
    c,s = cos(turn*pi/180),sin(turn*pi/180)
    place = lambda y,v: (right+c*y-s*v,up+s*y+c*v)
    for i,(text,*spans) in enumerate(words):
        shift = arrow[2][i] if flip else 0
        suffix = i==len(words)-1
        letters(o,x,z,low+(.032 if suffix else 0),SUFFIX if suffix else CAP,
                [(ch,y+shift,w) for ch,(y,w) in zip(text,spans)],side,rot,place=place)
    if arrow:
        hand,centre = (-1,arrow[1]) if flip else (1,arrow[0])
        shape = [(.0698,0),(0,.0409),(.0028,.0167),(-.0233,.0163),(-.0233,-.0163),(.0028,-.0167),(0,-.0409)]
        k = .5**.5
        panel(o,'arrow','white',x,z,[place(centre+hand*((u-v)*k-.0103),(u+v)*k-.0053) for u,v in shape],side,rotation=rot)


def bracket(o,edge,rot,up=False):
    """Cast saddle on the edge of a blade: two cheeks 14 cm long that reach 23 mm over the edge, with a recessed screw near
    each end and two rivets between. Measured at g4041/1, g4043/1 and N24 408/1, 2337/4, 4481/1, 6554/1."""
    s = -1 if up else 1   # The jaws point to the blade.
    path = 'traffic_control/sign/post'
    x = .0105
    o.box('saddle','cast_grey',rot @ Vector((0,0,edge+s*.0085)),(2*x,.14,.029),rot,path)
    for side in (-1,1):
        for y in (-.044,.044):
            a = rot @ Vector((side*x,y,edge+s*.0105))
            o.rod('recess','iron',a,a+rot @ Vector((side*.0004,0,0)),.0055,n=12,path=path)
        for y in (-.016,.016):
            a = rot @ Vector((side*x,y,edge+s*.007))
            o.rod('rivet','zinc',a,a+rot @ Vector((side*.0012,0,0)),.004,.003,n=10,path=path)


def cap(o,z):
    """Cast cap between the square post and the saddle of a blade whose lower edge is at z. A set screw in each side."""
    path = 'traffic_control/sign/post'
    half = .031
    o.box('cap','cast_grey',(0,0,z-.0305),(2*half,2*half,.049),path=path)
    for i in range(4):
        rot = Matrix.Rotation(i*pi/2,3,'Z')
        a = rot @ Vector((half,.008,z-.035))
        o.rod('recess','iron',a,a+rot @ Vector((.0004,0,0)),.0035,n=12,path=path)


def blade(o,z,label,turn=0,back=None,plain=False,seats=((0,0,0),(0,0,0))):
    """Street blade centred at height z. back is None for a blade with two faces, 'both' for
    boards on both sides of the post and 'front' for boards on its front side only. seats: see inscription, front and back."""
    rot = Matrix.Rotation(turn,3,'Z')
    key = label+'/plain' if plain and label+'/plain' in LAYOUT else label
    w = LAYOUT[key][0]
    x = .0055
    if back:
        front,rear = .0226,(-.0256 if back=='both' else .0201)   # on a 1 1/2 inch post
        o.box('blade','street_green',rot @ Vector((front+.0015,0,z)),(.003,w,HEIGHT),rot)
        panel(o,'reverse','aluminium',rear,z,rectangle(w,HEIGHT,.03),1,.0025,rotation=rot)
        x = front+.003
        for h in (-.106,.106):
            a = rot @ Vector((x,0,z+h))
            o.rod('bolt','zinc',a,a+rot @ Vector((.007,0,0)),.0095,.007,n=16)
            if back=='both':
                a = rot @ Vector((rear,0,z+h))
                o.rod('bolt','zinc',a,a-rot @ Vector((.007,0,0)),.0095,.007,n=16)
        inscription(o,x,z,key,1,rot,seats[0])
        return
    o.box('blade','street_green',(0,0,z),(.011,w,HEIGHT),rot)
    for h in (-1,1):
        o.box('hem','street_green',rot @ Vector((0,0,z+h*(HEIGHT/2-.005))),(.018,w,.0104),rot)
    for side,seat in zip((1,-1),seats):
        inscription(o,x,z,key,side,rot,seat)


def count(o):
    return {key:len(verts) for key,(verts,_) in o.parts.items()}


def hang(o,before,z,roll,slide=0,axis='X'):
    """Turn the parts added since before by roll degrees about the point at height z, right end up, and move them
    to the right. axis is the direction in which their front looks."""
    turn = Matrix.Rotation(roll*pi/180,3,axis)
    pivot = Vector((0,0,z))
    for key,(verts,_) in o.parts.items():
        n = before.get(key,0)
        verts[n:] = [turn @ (Vector(v)-pivot)+pivot+Vector((0,slide,0)) for v in verts[n:]]


def street_names():
    hung = {(x,y):rest for x,y,*rest in site['street_name_seats']}
    for x,y,az,z,label,*cross in site['street_names']:
        roll,slide,front,rear,*across = hung[x,y]
        seats = front,rear
        o = Instance('street_name',base((x,y)),direction(az))
        low = z-HEIGHT/2
        still = Matrix.Identity(3)
        if label=='Liberty St' and (not cross or cross==['parallel_parking']):
            # A front board, with a plain sheet behind it or behind the post.
            mount(o,z+(.7 if cross else .118))
            before = count(o)
            blade(o,z,label,back='front' if cross else 'both',seats=seats)
            hang(o,before,z,roll,slide)
        else:
            (bolted if [x,y] in site['bolted_posts'] else mount)(o,low-.02)
            cap(o,low)
            before = count(o)
            bracket(o,low,still)
            blade(o,z,label,seats=seats)
            hang(o,before,z,roll,slide)
        if cross==['parallel_parking']:
            turn = Matrix.Rotation(-pi/2,3,'Z')   # the plate stands square to the blade
            centre = z+.414
            outline = rectangle(12*IN,18*IN,.038)
            panel(o,'aluminium_blank','aluminium',.0202,centre,outline,1,.0025,path='traffic_control/sign/regulatory',rotation=turn)
            panel(o,'face','white',.0227,centre,outline,1,path='traffic_control/sign/regulatory',rotation=turn)
            panel(o,'keyline','street_green',.0227+INK,centre,rectangle(.289,.441,.031),1,
                  holes=[rectangle(.273,.425,.024)],path='traffic_control/sign/regulatory',rotation=turn)
            for h,line,width in ((.106,'PARALLEL',.236),(.002,'PARKING',.206),(-.102,'ONLY',.124)):
                legend(o,line,.0227+INK,centre+h,.059,'street_green',width=width,angle=turn,path='traffic_control/sign/regulatory')
            for h in (-.19,.19):
                a = turn @ Vector((.0230,0,centre+h))
                o.rod('bolt','zinc',a,a+turn @ Vector((.006,0,0)),.0085,.006,n=16,path='traffic_control/sign/regulatory')
        elif cross:
            quarter = Matrix.Rotation(pi/2,3,'Z')
            bracket(o,z+HEIGHT/2,still,True)
            # Round hub that joins the two saddles, N24 5469/4.
            o.rod('hub','cast_grey',(0,0,z+HEIGHT/2+.006),(0,0,z+.25-HEIGHT/2-.004),.032,.013,n=24,path='traffic_control/sign/post')
            before = count(o)
            bracket(o,z+.25-HEIGHT/2,quarter)
            blade(o,z+.25,cross[0],pi/2,plain=True)
            hang(o,before,z+.25-HEIGHT/2,*across,axis='Y')
        o.finish()
