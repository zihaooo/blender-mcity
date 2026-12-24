"""Fingerprint of the ground that the grass was placed on. Without bpy, for the scripts and the build."""
import hashlib

import numpy as np


def ground_key(site):
    """site: work/site.npz, from scripts/build/mesh.py. Heights and outlines count from a tenth of a millimetre."""
    with np.load(site) as data:
        parts = np.round(data['xyz']*1e4).astype('i8'), data['tri'].astype('i8'), data['ids'].astype('i8')
    return hashlib.sha256(b''.join(p.tobytes() for p in parts)).hexdigest()[:16]
