"""Slim cones with a grab loop. Dimensions in metres."""
from mcity.blender.parts import Vector, cos, np, pi


def looper_cone(o, lift=0, lean=(0,0)):
    """Slim trailblazer cone, 1.16 m high, with a grab loop and four reflective bands. `lift` is the height of the
    lawn above the bare ground, `lean` the offset of the axis per metre of height, east and north."""
    turn = o.obj.rotation_euler.z
    lean = (cos(turn)*lean[0]+np.sin(turn)*lean[1],cos(turn)*lean[1]-np.sin(turn)*lean[0])
    def axis(z):
        return lean[0]*z,lean[1]*z,lift+z
    def post(label,mat,a,b,r,s,n=24):
        o.rod(label,mat,axis(a),axis(b),r,s,n)
    def radius(z):
        return .094-.044*z
    post('foot','rubber',-.03,.045,.14,.125,8)
    for a,b,mat in ((.03,.19,'work_orange'),(.19,.355,'white'),(.355,.4,'work_orange'),(.4,.56,'gold'),(.56,.62,'work_orange'),
                    (.62,.77,'white'),(.77,.82,'work_orange'),(.82,.98,'gold'),(.98,1.035,'work_orange')):
        sheet = 0 if mat=='work_orange' else .001
        post('body' if mat=='work_orange' else 'band',mat,a,b,radius(a)+sheet,radius(b)+sheet)
    # Loop between two short necks, closed by a round knob.
    post('neck','work_orange',1.035,1.055,.047,.03,16)
    loop = [Vector(axis(1.082))+Vector((0,.027*cos(a),.03*np.sin(a))) for a in np.linspace(-pi/2,3*pi/2,21)]
    o.tube('loop','work_orange',loop,.011,8)
    post('neck','work_orange',1.108,1.125,.016,.024,16)
    post('knob','work_orange',1.125,1.145,.033,.033,16)
    post('knob','work_orange',1.145,1.158,.033,.018,16)
