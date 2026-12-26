"""Materials that show a picture: cloths, banners and posters, made from our own photos by scripts/measure/prints.py.

One sheet is one picture with one material, however many banners lie on it. Its values are base colours in display sRGB.
Instance.picture() of parts.py lays faces on a sheet. Gloss and folds of the material stand in finish.py, like those of all others.
"""
import json

import bpy
import numpy as np

from mcity import ROOT
from mcity.blender import finish
from mcity.blender.nodes import Net, picture

FOLDER = ROOT/'layout/fitted/prints'


def sheets():
    """Names of all sheets, with size in pixels and average base colour."""
    file = FOLDER/'sheets.json'
    return json.loads(file.read_text()) if file.exists() else {}


def spot(sheet, panel):
    """Function that gives the place on the sheet for a place on the panel: 0 to 1 across from its left edge, 0 to 1 up from its foot."""
    u0, v0, u1, v1 = sheets()[sheet]['panels'][panel]
    return lambda across, up: (u0+(u1-u0)*across, v0+(v1-v0)*up)


def onto(sheet, panel):
    """Function that gives the places on the sheet for MAP points on a panel that is given by its corners, or close in front of it."""
    a, b, _, d = np.array(json.loads((ROOT/'layout/placements/prints.json').read_text())[sheet]['panels'][panel]['corners'])
    flat, place = np.linalg.pinv(np.array([b-a, d-a]).T), spot(sheet, panel)
    return lambda points: [place(*flat @ (np.array(p)-a)) for p in points]


def materials():
    out = {}
    for name, sheet in sheets().items():
        file = FOLDER/f'{name}.png'
        if not file.exists():
            raise FileNotFoundError(f'{file} is missing. It is not in git: run scripts/measure/prints.py --sheet {name}')
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        if not m.node_tree:
            m.use_nodes = True
        finish.dress(m, [*sheet['average'], 1.])
        net = Net(m)
        place = net.new('ShaderNodeUVMap', uv_map='Print')
        node = net.new('ShaderNodeTexImage', image=picture(file, colour=True), extension='EXTEND')
        net.put(place.outputs[0], node.inputs[0])
        net.put(node.outputs[0], net.shader.inputs['Base Color'])
        m['average_base_colour'] = sheet['average']      # read by scripts/score/material_pass.py
        out[name] = m
    return out
