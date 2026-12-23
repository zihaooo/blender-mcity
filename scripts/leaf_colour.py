"""Leaf colour per plant: the photographs against the render's leaf colours.

The base-colour check of material_check.py needs patches of one single material, which the leaves of a tree never give.
Here a plant is measured as a whole: the mean colour of its leaf pixels in a July photograph, against the mean of the same pixels
in a lit render of the scene (leaf_pass.py). Leaves shine and pass light, so their base colour is not what a camera sees.
The rest follows material_check.py: each image is corrected by its own sunlit asphalt, brightness is ignored, a plant needs
three views and takes the median view, and it fits when the difference is at most 5 with both asphalt references.

A photograph's leaves are not where the model's leaves are, so a few pixels of sky, shade or background always enter the mean.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from skimage.color import deltaE_ciede2000

from assembly_audit import labels
from material_check import KERNEL, LINEAR, MARGIN, XYZ, homogeneous, lab_to_xyz, load, swatch, to_lab
from mcity.camera import render_to_photo, view_camera, view_files
from mcity.review import stem

LEAVES = ('leaf', 'needle', 'hedge')
GROUNDS = ('segment', 'intersection', 'highway', 'roundabout')
LEAST = 60   # pixels, as in material_check.py


def look(job):
    """Per view: the asphalt's colour and, for each plant, the mean colour of its leaf pixels, in the photograph and in the render."""
    folder, lit, view, leafy, black = job
    path, hood, sky = view_files(view)
    both = [cv2.imread(str(path)), render_to_photo(cv2.imread(str(lit/(stem(view)+'.png'))), view['cam'], view_camera(view))]
    mat, asm = labels(folder/'material', view).astype(int), labels(folder/'asm', view).astype(int)
    sun = render_to_photo(cv2.imread(str(folder/'sun'/(stem(view)+'.png'))), view['cam'], view_camera(view))[:, :, 0]
    low, high = np.min([i.max(axis=2) for i in both], axis=0), np.max([i.max(axis=2) for i in both], axis=0)
    fine = (hood == 0) & (low > 12) & (high < 250)
    # Asphalt: large sunlit patches, the median of each, as in material_check.observe.
    patch = homogeneous(mat.astype('uint16'), MARGIN) & homogeneous(asm.astype('uint16')) & (cv2.erode(sun, KERNEL) > 40) & (mat == black[0]) & np.isin(asm, black[1])
    ground = []
    for a in np.unique(asm[patch]):
        k = patch & (asm == a)
        if (k & fine).sum() >= max(LEAST, .5*k.sum()):
            ground.append(((k & fine).sum(), *(np.median(LINEAR[i[k & fine]][:, ::-1], axis=0) for i in both)))
    if sum(g[0] for g in ground) < 2000:
        return None
    ground = [np.average([g[n] for g in ground], axis=0, weights=[g[0] for g in ground]) for n in (1, 2)]
    # Leaves: inside the crown, whose outline has no gaps between the leaves, six pixels from its border.
    leaf = np.isin(mat, leafy)
    crown = cv2.erode(cv2.morphologyEx(leaf.astype('u1'), cv2.MORPH_CLOSE, MARGIN), MARGIN) > 0
    use = leaf & crown & fine
    # Sky shows between the branches of a real crown: leave out four pixels around it, and in both images all that is
    # brighter than sunlit asphalt. The second rule looks at brightness only, so it favours no hue.
    if sky is not None and Path(sky).exists():
        use &= cv2.dilate((cv2.imread(str(sky), 0) > 0).astype('u1'), np.ones((9, 9), 'u1')) == 0
    for image, g in zip(both, ground):
        use &= LINEAR[image][:, :, ::-1] @ XYZ[1] < g @ XYZ[1]
    yy, xx = np.nonzero(use)
    order = np.argsort(asm[yy, xx], kind='stable')
    yy, xx = yy[order], xx[order]
    rows = []
    for k in np.split(np.arange(len(yy)), np.flatnonzero(np.diff(asm[yy, xx]))+1):
        if len(k) >= LEAST:
            y, x = yy[k], xx[k]
            rows.append((asm[y[0], x[0]], len(k), *(LINEAR[i[y, x]][:, ::-1].mean(axis=0)/g for i, g in zip(both, ground)), np.bincount(mat[y, x]).argmax()))
    return rows


def differ(rgb, base):
    light = np.full(len(rgb), .15)
    a, b = to_lab(rgb, light), to_lab(base, light)
    return a, b, deltaE_ciede2000(a, b)


def srgb(lab):
    return swatch(np.linalg.solve(XYZ, lab_to_xyz(np.r_[45, lab[1:]])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True, help='Folder with material/, asm/ and sun/ of the July views')
    ap.add_argument('--lit', type=Path, required=True, help='Folder of leaf_pass.py')
    ap.add_argument('--tints', type=Path, nargs='+', required=True, help='colour_summary files of material_check.py, one per asphalt reference')
    ap.add_argument('--output', type=Path, required=True, help='CSV with one row per plant; a summary goes beside it')
    ap.add_argument('--woodland', nargs='*', default=['tree_line'], help='Families that fill the woodland outside, reported apart: they do not copy single trees')
    ap.add_argument('--limit', type=float, default=5.)
    ap.add_argument('--views', type=int, default=3, help='Fewest views of a plant')
    ap.add_argument('--jobs', type=int, default=5)
    opts = ap.parse_args()
    cv2.setNumThreads(1)
    views, table = load(opts.lit/'rendered.json'), load(opts.passes/'material/materials.json')
    names = load(opts.passes/'asm/assemblies.json')
    leafy = [i for i, row in enumerate(table) if row and row['name'].startswith(LEAVES)]
    black = next(i for i, row in enumerate(table) if row and row['name'] == 'asphalt')
    paved = [i for i, n in enumerate(names) if n and str(n).startswith(GROUNDS)]
    tint = np.array(table[black]['base'])/table[black]['base'][1]
    with ProcessPoolExecutor(opts.jobs) as pool:
        found = list(pool.map(look, [(opts.passes, opts.lit, v, leafy, (black, paved)) for v in views], chunksize=2))
    data = [(k, *row) for k, rows in enumerate(found) if rows for row in rows]
    view, asm, count, main_leaf = (np.array([r[n] for r in data], int) for n in (0, 1, 2, 5))
    photos, renders = (np.array([r[n] for r in data]) for n in (3, 4))
    renders = renders*tint   # the render's asphalt has its base colour
    tints = [np.array(load(p)['asphalt_tint_used']) for p in opts.tints]
    rows = []
    for a in np.unique(asm):
        k = np.flatnonzero(asm == a)
        name, error = str(names[a]), []
        for number, true in enumerate(tints):
            photo, model, each = differ(photos[k]*true, renders[k])
            mid, target = np.median(photo, axis=0), np.median(model, axis=0)
            error.append(float(deltaE_ciede2000(mid, target)))
            if number == 0:
                shown = mid, target, float(np.median(deltaE_ciede2000(photo, np.broadcast_to(mid, photo.shape))))
        fits = '' if len(k) < opts.views else 'yes' if max(error) <= opts.limit else 'no' if min(error) > opts.limit else 'unclear'
        rows.append(dict(plant=name, leaf=table[np.bincount(main_leaf[k]).argmax()]['name'].removesuffix('_new'), views=len(k), pixels=int(np.median(count[k])),
                         delta_e=round(error[0], 1), delta_e_other=round(error[-1], 1), view_scatter=round(shown[2], 1), fits=fits,
                         photo_a=round(shown[0][1], 1), photo_b=round(shown[0][2], 1), render_a=round(shown[1][1], 1), render_b=round(shown[1][2], 1),
                         photo_srgb=srgb(shown[0]), render_srgb=srgb(shown[1]), woodland=name.rsplit('_', 1)[0] in opts.woodland))
    rows.sort(key=lambda r: r['plant'])
    opts.output.parent.mkdir(parents=True, exist_ok=True)
    with opts.output.open('w', newline='') as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = dict(views=sum(rows is not None for rows in found), limit=opts.limit, fewest_views=opts.views)
    for title, some in (('site', [r for r in rows if not r['woodland']]), ('woodland', [r for r in rows if r['woodland']])):
        judged = [r for r in some if r['fits']]
        summary[title] = dict(seen=len(some), measured=len(judged), **{w: sum(r['fits'] == w for r in judged) for w in ('yes', 'unclear', 'no')},
                              median_delta_e=round(float(np.median([r['delta_e'] for r in judged])), 1) if judged else None)
    # A leaf kind follows the rule of a material: the median of its plants, wherever they stand.
    kinds = {}
    for r in rows:
        if r['fits']:
            kinds.setdefault(r['leaf'], []).append(r)
    summary['kinds'] = {}
    for k in sorted(kinds):
        e = [float(np.median([r[f] for r in kinds[k]])) for f in ('delta_e', 'delta_e_other')]
        summary['kinds'][k] = dict(plants=len(kinds[k]), delta_e=round(e[0], 1), delta_e_other=round(e[1], 1),
                                   fits='yes' if max(e) <= opts.limit else 'no' if min(e) > opts.limit else 'unclear')
    opts.output.with_name(opts.output.stem+'_summary.json').write_text(json.dumps(summary, indent=1)+'\n')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
