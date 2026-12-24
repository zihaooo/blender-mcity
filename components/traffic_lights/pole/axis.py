"""Axis and taper of the signal posts. Many lean; the offsets are measured from the listed position."""
import json
from mcity.blender.parts import Matrix, Vector, base, placements


supports = json.loads((placements/'signal_supports.json').read_text())
# Posts without a name go by the first head they carry.
FEET = {**supports['posts'],**{'local_%02d'%ids[0]:at for at,ids in supports['mounted'] if not isinstance(at,str)}}


def offset(key, z):
    """Horizontal distance of the post axis from its listed position at a MAP height."""
    if key not in supports['lean']:
        return Vector((0,0,0))
    foot,top = (Vector((*p,0)) for p in supports['lean'][key])
    if key not in supports['tops']:
        # A short post without a measured top is moved, not tilted.
        return foot
    low = base(FEET[key]).z
    return foot.lerp(top,(z-low)/(supports['tops'][key]-low))


def tilt(key):
    """Rotation of a post that leans."""
    low = base(FEET[key]).z
    a,b = offset(key,low),offset(key,low+1)
    return Vector((0,0,1)).rotation_difference(b-a+Vector((0,0,1))).to_matrix() if a != b else Matrix.Identity(3)


def timber(key):
    return key.startswith(('gate_','cluster_','east_')) or key in ('west_n','west_s')


def taper(key):
    """Radius of a post at its foot and at its top."""
    if key in ('local_46','local_66','local_67','local_68'):
        return .054,.054
    if key in ('local_02','local_12','local_13','local_19','local_53','local_59','local_61'):
        return .057,.057
    if key in supports['taper']:
        return supports['taper'][key]
    return (.18,.134) if key.startswith('mast') else (.163,.095)


def radius(key, z):
    """Radius of a post at a MAP height."""
    a,b = taper(key)
    low = base(FEET[key]).z
    return a+(b-a)*(z-low)/(supports['tops'][key]-low) if a != b else a
