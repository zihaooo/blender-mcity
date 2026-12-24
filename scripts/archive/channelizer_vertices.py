"""Read world vertices for the component outline checks from two saved scenes."""
import argparse
from pathlib import Path
import sys

import bpy
import numpy as np


def extract(path):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()),load_ui=False,use_scripts=False)
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or not obj.parent:
            continue
        if obj.parent.name.startswith('drum_') and obj.name.endswith(('_grip','_tyre')):
            yield obj
        if obj.parent.name.startswith('cone_') and obj.name.endswith(('_shell','_foot')):
            yield obj


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenes',type=Path,nargs=2,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    data = {}
    for i,path in enumerate(args.scenes):
        for obj in extract(path):
            data[f'{i}_{obj.name}'] = np.array([obj.matrix_world@v.co for v in obj.data.vertices])
    np.savez_compressed(args.output,**data)
