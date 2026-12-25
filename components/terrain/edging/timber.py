"""Old sleepers laid as an edging. Dimensions in metres."""
from mcity.blender.parts import Matrix, np


def timber(o, top, length, width, rise=0):
    """Old sleeper laid as an edging, given by the height of the middle of its top and how much its +Y end lies above the
    other one. The soil hides its lower part."""
    z = top-o.obj.location.z
    o.box('timber','driftwood',(0,0,z-.21),(width,length,.42),Matrix.Rotation(np.arctan2(rise,length),3,'X'))
