"""Furniture and equipment: what stands where, read from layout/placements. Each builder lives in the folder of its group."""
from inspect import getsourcefile
import json
from pathlib import Path
from components.enclosure.fence.lattice import lattice
from components.roadside_unit.cabinet.shell import leaned
from components.enclosure.gate.sliding_gate import gate_panel, gate_sensor, keypad
from components.misc.loose import bowl, hose, loose_block, loose_board, pipes
from components.misc.pump_trailer import pump_trailer
from components.road_protection.bollard.post import guard_post, light_bollard, pipe_post
from components.shared.surface import finished_surface
from components.street_furniture.amenity.bin import bin
from components.street_furniture.amenity.call_post import call_post
from components.street_furniture.amenity.dispenser import dispenser
from components.street_furniture.amenity.dumpster import dumpster
from components.street_furniture.amenity.fire_equipment import fire_extinguisher, safety_case
from components.street_furniture.amenity.mailbox import mailbox
from components.street_furniture.amenity.rack import bike_rack
from components.street_furniture.seating.bench import bench
from components.street_furniture.seating.chair import chair
from components.street_furniture.seating.console_table import console_table
from components.street_furniture.seating.mesh_chair import mesh_chair
from components.street_furniture.seating.table import table
from components.street_furniture.seating.yard import bar_box, picnic_table
from components.structure.foundation.slab import equipment_slab, footing
from components.terrain.edging.timber import timber
from components.traffic_control.channelizer.looper_cone import looper_cone
from components.traffic_control.sign.construction.stand import ballast
from components.utility.power.cabinet import pad_cabinet, pole_box, steel_cabinet
from components.utility.power.junction_box import junction_box
from components.utility.power.meter_stand import meter_stand
from components.utility.power.pipe_frame import pipe_frame
from components.utility.power.switch_stand import stand
from components.utility.power.transformer import cooler_transformer, switch_rack, vent_transformer
from components.utility.power.yard_gate import brick_transformer, meter_rack, switch_cabinet
from components.utility.water.drain_end import drain_end
from components.utility.water.hose_block import hose_block
from mcity.blender.parts import Instance, ROOT, Vector, base, direction, ground, np, pi, placements, site

WALK = .115     # height of the walks above the bare ground
BUILD = {f.__name__: f for f in (
    bar_box, bike_rack, call_post, drain_end, dumpster, equipment_slab, fire_extinguisher, footing, gate_panel, gate_sensor, guard_post, hose_block,
    junction_box, keypad, light_bollard, loose_block, loose_board, looper_cone, mailbox, meter_rack, pad_cabinet, picnic_table, pipe_frame, pipe_post,
    pole_box, pump_trailer, safety_case, steel_cabinet, switch_cabinet, switch_rack, timber, vent_transformer)}
MAKES = {('pad_transformer', 'cooler'): cooler_transformer, ('pad_transformer', 'bricks'): brick_transformer,
         ('switch_rack', 'stand'): stand, ('switch_rack', 'meters'): meter_stand}     # types of several makes: the first field names the make
TOWN = {f.__name__: f for f in (bench, bin, bowl, chair, console_table, dispenser, mesh_chair, table)}
LEANING = 'bench', 'console_table', 'dispenser'     # they lean with the walk below them, along their length


def place(kind, xyz, yaw, build, *row, lean=None, **form):
    o = Instance(kind, xyz, yaw)
    o.obj['source'] = str(Path(getsourcefile(build)).resolve().relative_to(ROOT))
    build(o, *row, **form)
    o.finish(lean or (slope(xyz, yaw) if kind in LEANING else None))


def slope(xyz, yaw):
    """Lean of a long object along its length, from the rise of the walk over one metre. Across it stands level in the photos."""
    (x, y), dx, dy = xyz[:2], .5*np.cos(yaw), .5*np.sin(yaw)
    return leaned((ground(x+dx, y+dy)-ground(x-dx, y-dy), 0))


def on_walk(x, y, yaw, reach=.25):
    """Place and lean of small furniture with all its feet on the finished walk."""
    def high(a, b):
        return finished_surface().ray_cast((x+a*np.cos(yaw)-b*np.sin(yaw), y+a*np.sin(yaw)+b*np.cos(yaw), ground(x, y)+1), (0, 0, -1), 2)[0].z
    return Vector((x, y, high(0, 0))), leaned([(high(*d)-high(-d[0], -d[1]))/(2*reach) for d in ((reach, 0), (0, reach))])


def yard_equipment():
    rows = json.loads((placements/'equipment.json').read_text())
    for kind, x, y, facing, *row in rows['equipment']:
        make = MAKES.get((kind, row[0])) if row and isinstance(row[0], str) else None
        place(kind, base((x, y)), direction(facing), make or BUILD[kind], *(row[1:] if make else row))
    place('drain_pipes', base(rows['pipes'][0][0]), 0, pipes, rows['pipes'])
    for r, mat, points in rows['hoses']:
        place('hose', base(points[0][:2]), 0, hose, r, mat, points)
    for a, b, front in rows['lattice']:
        place('lattice', base(a), np.arctan2(b[1]-a[1], b[0]-a[0]), lattice, a, b, front)


def furniture():
    """Along the two return walls of the town streets."""
    for x, y, az, kind, *shape in site['furniture']:
        place(kind, base((x, y), WALK), direction(az)-pi/2, TOWN[kind], *shape)
    # Measured with their feet on the slope of the walk.
    for x, y, az, make, *shape in site['leaning_furniture']:
        yaw = direction(az)-pi/2
        at, lean = on_walk(x, y, yaw)
        place({'mesh_chair': 'chair'}.get(make, make), at, yaw, TOWN[make], *shape, lean=lean)
    # Sandbags across the feet of two tables.
    for x, y, az, mat in site['table_bags']:
        place('sandbag', base((x, y), WALK), 0, ballast, 0, 0, direction(az), scale=1.05, draped=True, mat=mat)
