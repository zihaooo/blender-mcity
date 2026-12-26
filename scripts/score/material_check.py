"""Check Stage 1 materials against the July photographs: base colour and surface kind.

Inputs are three passes of the saved scene over one camera sample:
  scripts/score/material_pass.py --kind material, --kind sun, and render.py --assembly-pass
plus the world triangles with a material index for each (--triangles).

  colour  Base colour, independent of lighting. Sunlit pixels only. Each photo is
          corrected so that its own asphalt has the tint of asphalt measured against
          white road paint. Brightness is ignored: both colours get the same luminance.
  draw    Blind crops for the kind check. Points are uniform over the visible surface
          of each material. The sheets do not show what the model uses.
  score   Join the labels made from those sheets and weight them by visible area.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from skimage.color import deltaE_ciede2000, xyz2lab

from mcity.passes import labels
from mcity.camera import project, render_to_photo, view_camera, view_files
from mcity.review import stem
from surface_points import cover, dice, pick

CODE = np.arange(256)/255
LINEAR = np.where(CODE <= .04045, CODE/12.92, ((CODE+.055)/1.055)**2.4)
XYZ = np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]])
KERNEL = np.ones((7, 7), 'u1')
MARGIN = np.ones((13, 13), 'u1')   # keeps colour samples six pixels from a boundary
REACH = 40.
CODES = 4096   # one more than the highest number that the passes can hold: three channels of four bits
# Reflections, shader networks or what stands behind them decide the apparent colour of these. A print has many colours and no single one to compare.
UNSCORED = {'window', 'window_back', 'pane', 'clear', 'globe_clear', 'glass_bronze', 'window_glass', 'glass_shelter', 'front_print', 'banner_print', 'window_print', 'screen_mesh', 'lit_red', 'lit_amber', 'lit_green', 'led_off'}
KINDS = ('asphalt', 'concrete', 'gravel', 'grass', 'foliage', 'marking', 'manufactured', 'wood',
         'masonry', 'glass', 'fabric', 'cladding', 'soil', 'sky', 'occluded')
# A kind is wrong only against another one of its family. Weeds, sky or a vehicle at
# the marker is missing or misplaced geometry, which the recall measures.
GROUND = {'asphalt', 'concrete', 'gravel', 'grass', 'soil', 'marking'}
OBJECT = {'manufactured', 'wood', 'masonry', 'glass', 'fabric', 'cladding'}
ACCEPT = {
    'asphalt': 'asphalt', 'pad': 'asphalt', 'lane': 'concrete', 'concrete': 'concrete', 'walk_concrete': 'concrete', 'curb': 'concrete', 'collar': 'concrete', 'pipe_concrete': 'concrete',
    'gravel': 'gravel', 'grass': 'grass', 'soil': 'soil', 'mulch': 'soil', 'bare_earth': 'soil', 'riprap': 'gravel', 'hedge': 'foliage', 'leaf': 'foliage', 'pine': 'foliage',
    'cloth': 'fabric', 'banner': 'fabric', 'banner_blue': 'fabric',
    'roofing': 'cladding', 'driftwood': 'wood', 'container': 'cladding',
    **{f'bark_{n}': 'wood' for n in ('birch', 'dark', 'lilac', 'pine', 'spruce')},
    'bark': 'wood', 'wood': 'wood', 'ply': 'wood cladding', 'dark_ply': 'wood cladding', 'brick': 'masonry',
    'plinth': 'concrete masonry', 'tactile': 'manufactured concrete', 'fence': 'fabric', 'siding': 'cladding',
    'store': 'cladding manufactured', 'cream': 'cladding manufactured', 'box_white': 'manufactured', 'mint': 'cladding', 'ochre': 'cladding',
    'trim': 'manufactured cladding wood', 'awning': 'fabric cladding', 'blue': 'marking concrete', 'blue_paint': 'marking', 'black_paint': 'marking', 'marker_base': 'manufactured', 'garage_siding': 'cladding', 'office_siding': 'cladding', 'shop_blue': 'cladding', 'print_cream': 'cladding', 'shingle': 'cladding',
    'sheathing': 'cladding', 'membrane': 'cladding',
    # Tones of the printed panels on facade_003, the lemon trim of facade_002, and field stones.
    **{f'print_{n}': 'cladding' for n in ('rose', 'blue', 'sky', 'deep', 'haze', 'pale', 'yellow', 'mint', 'door', 'glass',
                                            'black', 'ink', 'stone', 'slate', 'tan', 'awning', 'poster', 'sign', 'mauve', 'taupe',
                                            'umber', 'teal', 'curtain', 'shingle', 'peach', 'navy', 'valance', 'ivory', 'white', 'leaf')},
    # Skirt of the garage, shaded foot of the office container (as 'oxide'), boards of the office deck, weathered timber.
    'far_roof': 'cladding', 'far_brick': 'masonry',
    'garage_skirt': 'cladding', 'oxide_dark': 'manufactured cladding', 'deck_board': 'wood', 'weathered_wood': 'wood',
    'pale_yellow': 'cladding manufactured', 'boulder': 'concrete masonry',
    # Corner walls at the shop fronts and their wire screens, read blind on 24 crops; post_yellow is also the trim of facade_002, like gold.
    'wall_panel': 'cladding', 'screen_mesh': 'glass fabric', 'post_yellow': 'manufactured cladding',
    'window': 'glass', 'window_back': 'glass cladding', 'pane': 'glass', 'clear': 'glass', 'glass_bronze': 'glass', 'logo': 'marking manufactured',
    'bronze': 'manufactured cladding', 'slate': 'manufactured cladding fabric', 'navy': 'manufactured cladding',
    'oxide': 'manufactured cladding', 'vermilion': 'manufactured cladding', 'green_dark': 'manufactured cladding',
    'metal': 'manufactured cladding', 'aluminium': 'manufactured', 'gold': 'manufactured cladding',
    # Names of v28 for parts that had one of the names above: each keeps the entry of its old name. Where a new name joins two
    # old ones (galvanised, post_zinc, stand_red), it has none and counts as 'manufactured' only.
    'globe_clear': 'glass', 'globe_opal': 'manufactured cladding wood', 'hydrant_steel': 'manufactured cladding', 'block_plastic': 'manufactured cladding fabric',
    'sheet_gold': 'manufactured cladding', 'sheet_navy': 'manufactured cladding', 'sheet_red': 'manufactured cladding', 'bag_film_yellow': 'manufactured cladding',
    'sheet_pale_yellow': 'cladding manufactured', 'sheet_maize': 'marking manufactured',
    # Names of v29, by the same rule. aluminium_bright, fence_zinc and pole_zinc join names with different entries and have none.
    'pole_wood': 'wood', 'bollard_footing': 'concrete masonry', 'conduit_grey': 'manufactured cladding wood', 'tub_white': 'manufactured cladding wood',
    'cabinet_print': 'manufactured cladding', 'dispenser_green': 'manufactured cladding', 'outlet_bronze': 'manufactured cladding',
    # Second set of v29, by the same rule; sleeve_cream joins two names with different entries and has none.
    'banner_vinyl': 'fabric', 'footing_dull': 'concrete', 'footing_pale': 'concrete', 'post_paint': 'manufactured cladding', 'post_sleeve': 'manufactured cladding',
    'pole_box_grey': 'manufactured cladding wood', 'snowmaker_white': 'manufactured cladding wood',
    # Third set of v29, by the same rule. arm_zinc, ceiling_zinc, grating_zinc, pole_box_beige and sheet_yellow_bright come from names without an entry
    # or with 'manufactured' alone and need none.
    'office_vinyl': 'cladding', 'garage_steel': 'cladding', 'garage_roof': 'cladding', 'shed_siding': 'cladding', 'block_bleached': 'manufactured cladding fabric',
    'window_glass': 'glass', 'glass_shelter': 'glass',
    # Prints from our own photos, by the same rule: the front with the printed panels, the fence banners, the shop windows.
    'front_print': 'cladding', 'banner_print': 'fabric', 'window_print': 'glass cladding',
    # Flowers of the planters: plants, although their old names (gold, vermilion, trim) belong to made things. leaf_planter needs no entry.
    'petal_orange': 'foliage', 'petal_purple': 'foliage', 'petal_cream': 'foliage', 'casing_grey': 'manufactured cladding wood',
    # Walls of two shops on facade_001 (were slate), and the tan plywood behind the fronts, which has the entry of ply.
    'shop_grey': 'manufactured cladding fabric', 'shop_slate': 'manufactured cladding fabric', 'deal': 'wood cladding',
    # Plinths of the shop fronts (brick_black is painted brick, its old name was iron), weathered wood, back of the printed cloth. table_steel needs none.
    'brick_front': 'masonry', 'brick_black': 'masonry', 'board_grey': 'wood', 'leg_grey': 'wood', 'lath_grey': 'wood', 'lath_grey_mirrored': 'wood',
    'cloth_back': 'manufactured cladding',
}


def load(path):
    return json.loads(Path(path).read_text())


def homogeneous(ids, kernel=KERNEL):
    return (cv2.erode(ids, kernel) == ids) & (cv2.dilate(ids, kernel) == ids) & (ids > 0)


def observe(job):
    """Median linear RGB of each sunlit (assembly, material) patch in one photo."""
    folder, view = job
    path, hood, _ = view_files(view)
    photo = cv2.imread(str(path))
    mat, asm = labels(folder/'material', view), labels(folder/'asm', view)
    sun = render_to_photo(cv2.imread(str(folder/'sun'/(stem(view)+'.png'))), view['cam'], view_camera(view))[:, :, 0]
    top = photo.max(axis=2)
    ok = homogeneous(mat, MARGIN) & homogeneous(asm) & (hood == 0) & (cv2.erode(sun, KERNEL) > 40) & (top > 12)
    lit = ok & (top < 250)
    yy, xx = np.nonzero(ok)
    key = asm[yy, xx].astype(int)*CODES + mat[yy, xx]
    rows = []
    order = np.argsort(key, kind='stable')
    cuts = np.flatnonzero(np.diff(key[order]))+1
    for group in np.split(order, cuts):
        if len(group) < 60:
            continue
        use = group[lit[yy[group], xx[group]]]
        if len(use) < .5*len(group):   # clipped: hue is unreliable
            continue
        rgb = np.median(LINEAR[photo[yy[use], xx[use]]][:, ::-1], axis=0)
        rows.append((key[group[0]]//CODES, key[group[0]] % CODES, len(use), *rgb))
    return rows


def to_lab(rgb, luminance):
    """CIELAB (D65) of a chromaticity, set to a given luminance."""
    xyz = np.asarray(rgb) @ XYZ.T
    xyz = xyz*(np.asarray(luminance)/xyz[..., 1])[..., None]
    return xyz2lab(xyz, illuminant='D65', observer='2')


def colour(opts):
    views, table = load(opts.passes/'material/rendered.json'), load(opts.passes/'material/materials.json')
    assert views == load(opts.passes/'sun/rendered.json') == load(opts.passes/'asm/rendered.json')
    names = load(opts.passes/'asm/assemblies.json')
    index = {row['name']: i for i, row in enumerate(table) if row}
    with ProcessPoolExecutor(opts.jobs) as pool:
        found = list(pool.map(observe, [(opts.passes, v) for v in views], chunksize=4))
    data = np.array([(k, *row) for k, rows in enumerate(found) for row in rows])
    view, asm, mat, count, rgb = data[:, 0].astype(int), data[:, 1].astype(int), data[:, 2].astype(int), data[:, 3], data[:, 4:]

    def anchor(name, collection_kinds, least):
        out = np.full((len(views), 3), np.nan)
        for k in range(len(views)):
            i = np.flatnonzero((view == k) & (mat == index[name]) &
                               [names[a].startswith(collection_kinds) for a in asm])
            if count[i].sum() >= least:
                out[k] = np.average(rgb[i], axis=0, weights=count[i])
        return out
    ground = ('segment', 'intersection', 'highway', 'roundabout')
    asphalt, paint = anchor('asphalt', ground, 2000), anchor('white', ground, 300)
    # White paint must be clearly brighter than the pavement around it.
    both = np.isfinite(asphalt[:, 0]) & np.isfinite(paint[:, 0]) & (paint[:, 1] > 1.6*asphalt[:, 1])
    ratio = asphalt[both]/paint[both]
    ratio = ratio/ratio[:, 1:2]
    tint = np.median(ratio, axis=0)
    rng = np.random.default_rng(1)
    boot = np.median(ratio[rng.integers(len(ratio), size=(2000, len(ratio)))], axis=1)
    limits = np.percentile(boot, [2.5, 97.5], axis=0)
    measured = tint
    if opts.asphalt_tint:
        tint = np.array([opts.asphalt_tint[0], 1, opts.asphalt_tint[1]])
    gain = (tint/asphalt)[view]
    usable = np.isfinite(gain[:, 0])
    corrected = rgb*gain
    raw = np.nanmedian(asphalt/asphalt[:, 1:2], axis=0)

    areas = visible_area(opts, table)
    results, objects = [], []
    for i, row in enumerate(table):
        if row is None or row['base'] is None or row['name'] in UNSCORED:
            continue
        base = np.array(row['base'])
        light = float(np.maximum(base @ XYZ[1], .02))
        target = to_lab(base, light)
        use = np.flatnonzero(usable & (mat == i))
        each = []
        for a in np.unique(asm[use]):
            j = use[asm[use] == a]
            lab = to_lab(corrected[j], np.full(len(j), light))
            mid = np.median(lab, axis=0)
            each.append(mid)
            objects.append(dict(assembly=names[a], material=row['name'], views=len(j),
                                delta_e=round(float(deltaE_ciede2000(mid, target)), 1),
                                photo_a=round(mid[1], 1), photo_b=round(mid[2], 1),
                                model_a=round(target[1], 1), model_b=round(target[2], 1)))
        if not each:
            results.append(dict(material=row['name'], area_m2=round(areas[i], 1), objects=0, views=0))
            continue
        photo = np.median(each, axis=0)
        every = to_lab(corrected[use], np.full(len(use), light))
        scatter = np.median(deltaE_ciede2000(every, np.broadcast_to(photo, every.shape)))
        chroma = np.hypot(photo[1], photo[2]), np.hypot(target[1], target[2])
        hue = [np.degrees(np.arctan2(c[2], c[1])) for c in (photo, target)]
        linear = np.linalg.solve(XYZ, lab_to_xyz(photo)).clip(0, 1)
        results.append(dict(
            material=row['name'], area_m2=round(areas[i], 1), objects=len(each), views=len(use),
            delta_e=round(float(deltaE_ciede2000(photo, target)), 1), view_scatter=round(float(scatter), 1),
            photo_chroma=round(chroma[0], 1), model_chroma=round(chroma[1], 1),
            hue_shift_deg=round((hue[1]-hue[0]+180) % 360-180, 0) if min(chroma) > 6 else '',
            model_srgb=swatch(base), photo_srgb=swatch(linear)))
    opts.output.mkdir(parents=True, exist_ok=True)
    fields = list(max(results, key=len))
    results.sort(key=lambda r: -r['area_m2'])
    for name, rows, columns in (('colour.csv', results, fields), ('colour_objects.csv', objects, list(objects[0]))):
        with (opts.output/name).open('w', newline='') as file:
            writer = csv.DictWriter(file, columns)
            writer.writeheader()
            writer.writerows(rows)
    # Patches that miss their object measure its neighbour. The list comes from looking at them.
    review = opts.output/'colour_review.csv'
    missed = set()
    if review.exists():
        with review.open() as file:
            missed = {r['material'] for r in csv.DictReader(file) if r['on_object'] == 'no'}
    done = [r for r in results if r.get('views', 0) >= 3 and r['objects'] and r['material'] not in missed]
    weight, error = (np.array([r[k] for r in done], float) for k in ('area_m2', 'delta_e'))
    summary = dict(
        photos=len(views), corrected_photos=int(np.isfinite(asphalt[:, 0]).sum()), photos_with_paint=int(both.sum()),
        asphalt_tint_vs_paint=measured.round(3).tolist(), asphalt_tint_used=np.round(tint, 3).tolist(), tint_95=limits.round(3).tolist(), raw_photo_asphalt=raw.round(3).tolist(),
        model_asphalt=(np.array(table[index['asphalt']]['base'])/table[index['asphalt']]['base'][1]).round(3).tolist(),
        materials_scored=len(done), patches_missed_object=sorted(missed),
        scored_by_texture_average=[row['name'] for row in table if row and row.get('averaged')],
        materials_unscored=[r['material'] for r in results if r not in done and r['material'] not in missed],
        median_delta_e=float(np.median(error)),
        materials_within_5=int((error <= 5).sum()), materials_over_10=int((error > 10).sum()),
        area_within_5=round(float(weight[error <= 5].sum()/weight.sum()), 3),
        area_over_10=round(float(weight[error > 10].sum()/weight.sum()), 3))
    (opts.output/'colour_summary.json').write_text(json.dumps(summary, indent=1)+'\n')
    print(json.dumps(summary, indent=1))
    for r in results:
        print(*[r.get(k, '') for k in fields])


def lab_to_xyz(lab):
    fy = (lab[0]+16)/116
    f = np.array([fy+lab[1]/500, fy, fy-lab[2]/200])
    return np.where(f > 6/29, f**3, 3*(6/29)**2*(f-4/29))*[.95047, 1, 1.08883]


def swatch(linear):
    c = np.asarray(linear, float).clip(0, 1)
    c = np.where(c <= .0031308, 12.92*c, 1.055*c**(1/2.4)-.055)
    return '#%02x%02x%02x' % tuple(np.rint(c*255).astype(int))


# Surface points and what the cameras see of them.
def points(opts, table, per=2500, seed=20261222):
    with np.load(opts.triangles) as f:
        v, t, m, a = (f[k] for k in 'vtma')
        assert f['names'][1:].tolist() == [row['name'] for row in table if row]
        assemblies = f['asm']
    order = np.argsort(m, kind='stable')
    cut = np.searchsorted(m[order], np.arange(len(table)+1))
    xyz, material, owner, total = [], [], [], np.zeros(len(table))
    for i in range(1, len(table)):
        k = order[cut[i]:cut[i+1]]
        # Only the corners of this material: those of all plants together do not fit into the memory.
        p, q, r = (v[t[k, c]] for c in range(3))
        size = np.linalg.norm(np.cross(q-p, r-p), axis=1)/2
        longest = np.sqrt(np.maximum.reduce([((x-y)**2).sum(axis=1) for x, y in ((p, q), (q, r), (r, p))]))
        total[i] = size.sum()
        # Even points on the large faces and the middle of each small one, then a draw that belongs to their places.
        spacing = np.sqrt(total[i]/(8*per))
        large = np.flatnonzero(longest > spacing)
        at, face, area = cover(np.stack([p[large], q[large], r[large]], axis=1), spacing)
        small = np.flatnonzero(longest <= spacing)
        at, area = np.concatenate([at, (p[small]+q[small]+r[small])/3]), np.r_[area, size[small]]
        j = np.r_[large[face], small]
        few = pick(at, area, per, seed)
        xyz.append(at[few])
        material.append(np.full(len(few), i))
        j = j[few]
        owner.append(assemblies[a[k[j]]])
    return np.concatenate(xyz), np.concatenate(material), np.concatenate(owner), total


def seen(job):
    folder, view, xyz, material = job
    pose = np.array(view['pose'])
    d = np.linalg.norm(xyz-pose[:3, 3], axis=1)
    near = np.flatnonzero((d < REACH) & ((xyz-pose[:3, 3]) @ pose[:3, 2] > 1.5))
    uv = np.rint(project(xyz[near], pose, view['cam'], view_camera(view))[0]).astype(int)
    keep = ((uv >= 40) & (uv < [1880, 1160])).all(axis=1)
    near, uv = near[keep], uv[keep]
    ids = labels(folder/'material', view)
    good = homogeneous(ids) & (view_files(view)[1] == 0)
    hit = good[uv[:, 1], uv[:, 0]] & (ids[uv[:, 1], uv[:, 0]] == material[near])
    return near[hit], d[near[hit]], uv[hit]


def visible(opts, table):
    xyz, material, owner, total = points(opts, table)
    views = load(opts.passes/'material/rendered.json')
    best, where = np.full(len(xyz), np.inf), np.zeros((len(xyz), 3), int)
    with ProcessPoolExecutor(opts.jobs) as pool:
        jobs = [(opts.passes, v, xyz.astype('f'), material) for v in views]
        for k, (i, d, uv) in enumerate(pool.map(seen, jobs, chunksize=4)):
            better = d < best[i]
            best[i[better]] = d[better]
            where[i[better]] = np.c_[np.full(better.sum(), k), uv[better]]
    share = np.bincount(material, np.isfinite(best), minlength=len(table))/np.maximum(np.bincount(material, minlength=len(table)), 1)
    return xyz, material, owner, best, where, total*share, views


def visible_area(opts, table):
    cache = opts.passes/'visible.json'
    if not cache.exists():
        cache.write_text(json.dumps(visible(opts, table)[5].tolist()))
    return np.array(load(cache))


def crop(job):
    n, view, uv, d = job
    photo = cv2.imread(str(view_files(view)[0]))
    half = int(np.clip(1180*1.7/d, 75, 420))
    big = cv2.copyMakeBorder(photo, half, half, half, half, cv2.BORDER_CONSTANT)
    x, y = uv
    tile = cv2.resize(big[y:y+2*half, x:x+2*half], (230, 230), interpolation=cv2.INTER_AREA)
    fine = max(16, half//5)
    zoom = cv2.resize(big[y+half-fine:y+half+fine, x+half-fine:x+half+fine], (76, 76), interpolation=cv2.INTER_CUBIC)
    cv2.circle(tile, (115, 115), 11, (255, 0, 255), 2, cv2.LINE_AA)
    cv2.circle(zoom, (38, 38), 9, (255, 0, 255), 1, cv2.LINE_AA)
    tile[-76:, -76:] = zoom
    for c, w in (((0, 0, 0), 4), ((0, 255, 255), 1)):
        cv2.putText(tile, str(n), (5, 18), 0, .6, c, w, cv2.LINE_AA)
    return tile


def draw(opts):
    table = load(opts.passes/'material/materials.json')
    xyz, material, owner, best, where, area, views = visible(opts, table)
    (opts.passes/'visible.json').write_text(json.dumps(area.tolist()))
    chosen = []
    root = np.sqrt(area)
    for i in np.flatnonzero(area > .5):
        pool = np.flatnonzero((material == i) & np.isfinite(best))
        n = min(len(pool), int(np.clip(round(opts.count*root[i]/root.sum()), 3, 26)))
        chosen.extend(pool[np.argsort(dice(xyz[pool], opts.seed))[:n]].tolist())
    chosen = np.array(chosen)[np.argsort(dice(xyz[chosen], opts.seed+1))]
    opts.output.mkdir(parents=True, exist_ok=True)
    key = [dict(n=n, material=table[material[i]]['name'], assembly=str(owner[i]), xyz=xyz[i].round(2).tolist(),
                photo=stem(views[where[i, 0]]), uv=where[i, 1:].tolist(), metres=round(float(best[i]), 1)) for n, i in enumerate(chosen)]
    (opts.output/'class_key.json').write_text(json.dumps(key))
    jobs = [(n, views[where[i, 0]], where[i, 1:].tolist(), float(best[i])) for n, i in enumerate(chosen)]
    with ProcessPoolExecutor(opts.jobs) as pool:
        tiles = list(pool.map(crop, jobs, chunksize=4))
    tiles += [np.zeros_like(tiles[0])]*(-len(tiles) % 8)
    rows = [np.hstack(tiles[k:k+8]) for k in range(0, len(tiles), 8)]
    for k in range(0, len(rows), 6):
        cv2.imwrite(str(opts.output/f'class_sheet_{k//6}.jpg'), np.vstack(rows[k:k+6]), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(len(chosen), 'points on', len(np.unique(material[chosen])), 'materials')


def relook(opts):
    """Use the readings of an earlier version: what a photograph shows at a pixel does not change with the scene. The
    material and the object behind each of these pixels are read anew from the renders of this scene."""
    key, table = load(opts.known), load(opts.passes/'material/materials.json')
    objects = load(opts.passes/'asm/assemblies.json')
    views = {stem(v): v for v in load(opts.passes/'material/rendered.json')}
    by_photo, changed = {}, []
    for k in key:
        by_photo.setdefault(k['photo'], []).append(k)
    for photo, rows in by_photo.items():
        material, owner = (labels(opts.passes/kind, views[photo]) for kind in ('material', 'asm'))
        for k in rows:
            x, y = k['uv']
            now = [(t[i] or {'name': 'none'}) if i else {'name': 'none'} for t, i in ((table, material[y, x]), ([o and dict(name=o) for o in objects], owner[y, x]))]
            now = dict(material=now[0]['name'], assembly=now[1]['name'])
            if any(k[q] != now[q] for q in now):
                changed.append((k['n'], k['material'], k['assembly'], now['material'], now['assembly']))
                k.update(now)
    opts.output.mkdir(parents=True, exist_ok=True)
    (opts.output/'class_key.json').write_text(json.dumps(key))
    area, read = visible_area(opts, table), {k['material'] for k in key}
    share = sum(a for a, row in zip(area, table) if row and row['name'] in read)/area.sum()
    other = [c for c in changed if c[1] != c[3]]
    print(len(key), 'readings used again;', len(other), 'show another material now', other[:20], 'and', len(changed)-len(other), 'the same material on another object')
    print(f'Materials with readings cover {share:.1%} of the visible surface.')


def score(opts):
    key = load(opts.output/'class_key.json')
    with (opts.output/'class_labels.csv').open() as file:
        seen_kind = {int(r['n']): r['kind'] for r in csv.DictReader(file)}
    assert set(seen_kind) == {k['n'] for k in key} and set(seen_kind.values()) <= set(KINDS)
    blind = judge(opts, key, seen_kind, 'class_results_blind.csv')
    review = opts.output/'class_review.csv'
    if review.exists():
        with review.open() as file:
            changed = {int(r['n']): r['kind'] for r in csv.DictReader(file)}
        assert set(changed) <= set(seen_kind) and set(changed.values()) <= set(KINDS)
        seen_kind.update(changed)
    summary = judge(opts, key, seen_kind, 'class_results.csv', show=True)
    summary = dict(blind=blind, reviewed=summary)
    (opts.output/'class_summary.json').write_text(json.dumps(summary, indent=1)+'\n')
    print(json.dumps(summary))


def judge(opts, key, seen_kind, name, show=False):
    table = load(opts.passes/'material/materials.json')
    area = dict(zip([row and row['name'] for row in table], visible_area(opts, table)))
    rows = []
    for k in key:
        # Leaves and needles carry the species in their names: leaf_elm, needle_blue_new.
        plant = k['material'].startswith(('leaf_', 'needle_'))
        accept = ['foliage'] if plant else ACCEPT.get(k['material'], 'manufactured').split()
        if k['material'] in ('white', 'yellow', 'yellow_bright', 'yellow_deep', 'yellow_pale') and k['assembly'].startswith(('segment', 'intersection', 'highway', 'roundabout')):
            accept = ['marking']
        # The print on a wrapped cabinet shares colours with the shop fronts. The cabinet is a manufactured object.
        if accept == ['cladding'] and k['assembly'].startswith(('blue_cabinet_', 'cabinet_')):
            accept = ['manufactured']
        kind = seen_kind[k['n']]
        # A reading of an earlier scene may meet the sky in this one: geometry that moved or went, not a wrong surface.
        related = any({kind, e} <= family for family in (GROUND, OBJECT) for e in accept)
        rows.append(dict(k, expected='/'.join(accept), seen=kind,
                         result='occluded' if k['material'] == 'none' else 'right' if kind in accept else 'wrong' if related else 'occluded'))
    with (opts.output/name).open('w', newline='') as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    def estimate(rows, weights):
        good = total = 0
        for name, w in weights.items():
            r = [x['result'] for x in rows if x['material'] == name and x['result'] != 'occluded']
            if r:
                good, total = good+w*r.count('right')/len(r), total+w
        return good/total
    lost = [(r['n'], r['photo'], r['uv'], r['seen']) for r in rows if r['material'] == 'none']
    if show and lost:   # also a sign that an object went missing
        print(f'{len(lost)} readings left out, because the scene shows the sky there (n, photo, pixel, seen in the photo):', lost)
    judged = [r for r in rows if r['result'] != 'occluded']
    names = sorted({r['material'] for r in judged})
    rng = np.random.default_rng(3)
    groups = {n: [r for r in judged if r['material'] == n] for n in names}

    def report(keep):
        w = {n: area[n] for n in names if keep(n)}
        draws = [estimate([g[i] for n in w for g in [groups[n]] for i in rng.integers(len(g), size=len(g))], w) for _ in range(500)]
        return dict(area_weighted=round(estimate(judged, w), 3), interval_95=np.percentile(draws, [2.5, 97.5]).round(3).tolist(),
                    area_m2=round(sum(w.values())))
    ground = {'asphalt', 'pad', 'lane', 'concrete', 'walk_concrete', 'curb', 'gravel', 'riprap', 'grass', 'mulch', 'bare_earth', 'blue', 'tactile'}
    summary = dict(points=len(rows), judged=len(judged), occluded=len(rows)-len(judged),
                   right=sum(r['result'] == 'right' for r in judged), all=report(lambda n: True),
                   ground=report(lambda n: n in ground), other=report(lambda n: n not in ground))
    for n in names if show else ():
        wrong = [r for r in groups[n] if r['result'] == 'wrong']
        if wrong:
            print(n, f"{len(wrong)}/{len(groups[n])} wrong", f'{area[n]:.0f} m2', [(r['n'], r['seen'], r['assembly'], *r['xyz'][:2], r['photo']) for r in wrong])
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('step', choices=('colour', 'draw', 'relook', 'score'))
    parser.add_argument('--passes', type=Path, required=True, help='Folder holding material/, sun/ and asm/')
    parser.add_argument('--triangles', type=Path, help='World triangles with material indices (.npz)')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--asphalt-tint', type=float, nargs=2, metavar=('R/G', 'B/G'),
                        help='Use this asphalt tint instead of the one measured against road paint')
    parser.add_argument('--known', type=Path, help='relook: class_key.json of the version whose crops were read')
    parser.add_argument('--count', type=int, default=240, help='Approximate number of blind crops')
    parser.add_argument('--seed', type=int, default=5)
    parser.add_argument('--jobs', type=int, default=16)
    options = parser.parse_args()
    cv2.setNumThreads(1)
    {'colour': colour, 'draw': draw, 'relook': relook, 'score': score}[options.step](options)
