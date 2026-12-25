"""Registration and checks only. Neither geometry nor colours feed the build."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

from mcity import ROOT, WORK
from mcity.ground import surface
from mcity.layout import surfaces, paint, outlines
from components.road_protection.guardrail.layout import stations

folder = ROOT / 'references/E3_wd6copcol'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('run')
parser.add_argument('--survey', type=Path, default=WORK/'n24_survey.png',
                    help='Registered ortho.py --n24 image for ground gaps')
args = parser.parse_args()
out = ROOT / 'eval/stage1' / args.run
out.mkdir(parents=True, exist_ok=True)


def fit_map(photo, xyz, colors):
    """Estimate a similarity from matched luminance patches, with outlier rejection."""
    h, w = photo.shape[:2]
    origin = np.array([xyz[:,0].min(), xyz[:,1].max()])
    scale = h/np.ptp(xyz[:,1])
    uv = np.rint((xyz[:,:2]-origin)*[scale,-scale]).astype(int)
    ok = ((uv >= 0) & (uv < [w,h])).all(axis=1)
    idx = uv[ok,1]*w + uv[ok,0]

    def blur(values=None):
        field = np.bincount(idx, weights=values, minlength=w*h).reshape(h,w)
        return cv2.GaussianBlur(field.astype('f'), (9,9), 1.5)

    weighted = blur(colors[ok].astype('f') @ [.299,.587,.114])
    view = (weighted / np.maximum(.01,blur())).astype('uint8')
    gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
    src, dst = [], []
    for i in range(0,h-200,100):
        for j in range(0,w-200,100):
            patch = gray[i+40:i+160,j+40:j+160]
            if np.std(patch)<9 or (patch>245).mean()>.1:
                continue
            corr = cv2.matchTemplate(view[i:i+200,j:j+200], cv2.GaussianBlur(patch,(7,7),1.5),
                                     cv2.TM_CCOEFF_NORMED)
            _, quality, _, (dx,dy) = cv2.minMaxLoc(corr)
            if quality > .5:
                src.append([j+100,i+100])
                dst.append([j+60+dx,i+60+dy])
    matrix, mask = cv2.estimateAffinePartial2D(np.array(src), np.array(dst), ransacReprojThreshold=2)
    print('Registration inliers', mask.sum(), 'of', len(mask))
    matrix = np.diag([1/scale,-1/scale]) @ matrix
    matrix[:,2] += origin
    print('Pixel to MAP affine', matrix)
    return cv2.invertAffineTransform(matrix)


with (folder/'overview.ply').open('rb') as f:
    for line in f:
        if line.startswith(b'element vertex'):
            count = int(line.split()[-1])
        if line.strip() == b'end_header':
            break
    cloud = np.fromfile(f, dtype=[('xyz','3f'),('rgb','3u1')], count=count)
photo = cv2.imread(str(folder/'wholedrive_top.png'))
xyz = cloud['xyz']
to_pixel = fit_map(photo, xyz, cloud['rgb'])
layers = surfaces()
# The original reference stops at the fence, with gaps on the return.
# Use the registered camera mosaic for gravel and holes on the test pad.
# Survey coordinates use the first sampled grid point and the flipped Y axis.
gravel = layers['gravel']
east = gravel.intersection(sh.box(131, 92, 174, 153))
if args.survey.exists():
    ortho = cv2.imread(str(args.survey))
    h,w = ortho.shape[:2]
    ppm = w/247
    assert abs(h-416*ppm)<1
    transform = np.vstack([to_pixel, [0,0,1]]) @ np.array(
        [[1/ppm,0,-45], [0,-1/ppm,(h-1)/ppm-43], [0,0,1]])
    mosaic = cv2.warpAffine(ortho,transform[:2],photo.shape[1::-1],flags=cv2.INTER_LINEAR)
    mask = np.zeros(photo.shape[:2], 'uint8')
    def fill(area, value):
        for polygon in sh.get_parts(area):
            for ring, val in [(polygon.exterior,value), *[(r,0) for r in polygon.interiors]]:
                p = np.array(ring.coords) @ to_pixel[:,:2].T + to_pixel[:,2]
                cv2.fillPoly(mask, [np.rint(p).astype('i')], val)
    fill(layers['segment'].buffer(-.4), 1)
    gaps = (mask>0) & (photo.min(2)>245)
    mask.fill(0)
    fill(east.buffer(1.8), 255)
    alpha = cv2.GaussianBlur(mask,(0,0),4).astype('f')/255
    alpha = np.maximum(alpha, gaps.astype('f')) * (mosaic.max(2)>8)
    photo = np.rint(photo+alpha[:,:,None]*(mosaic.astype('f')-photo)).astype('uint8')
else:
    print('No camera mosaic, showing all gravel contours over the reference alone')
# Draw gravel first so shared asphalt boundaries retain the pavement colour.
for color, polygons in [((79,132,255),[gravel,layers['pad_concrete']]),
                        ((30,215,255),outlines(layers)),
                        ((255,195,0),paint(layers).values())]:
    for geometry in polygons:
        for line in sh.get_parts(geometry.boundary):
            xy = np.array(line.coords)
            uv = np.rint(xy @ to_pixel[:,:2].T + to_pixel[:,2]).astype('i')
            cv2.polylines(photo,[uv], False,color,1,cv2.LINE_AA)
site = json.loads((ROOT/'layout/placements/site.json').read_text())
for knots in site['barriers']:
    uv = np.rint(np.asarray(knots) @ to_pixel[:,:2].T + to_pixel[:,2]).astype('i')
    cv2.polylines(photo,[uv],False,(190,88,101),3,cv2.LINE_AA)
for i,knots in enumerate(site['guardrails'],1):
    profile = site['guardrail_profiles'].get(str(i))
    xy = stations(knots,profile)[:,:2] if profile else np.asarray(knots)
    uv = np.rint(xy @ to_pixel[:,:2].T + to_pixel[:,2]).astype('i')
    cv2.polylines(photo,[uv],False,(214,54,183),2,cv2.LINE_AA)
    for pt in (uv[0],uv[-1]):
        cv2.circle(photo,pt,3,(214,54,183),-1,cv2.LINE_AA)
cv2.imwrite(str(out/'reference.jpg'), photo, [cv2.IMWRITE_JPEG_QUALITY,95])

# Robust site-wide vertical check. Compare median height of the reference
# samples within each occupied 1 m square to the fitted height at its centre.
x, y = np.floor(xyz[:,:2]).astype(int).T
cells, index, n = np.unique((x+80)*500+y+80,return_inverse=True,return_counts=True)
order = np.lexsort((xyz[:,2], index))
z_med = xyz[order[n.cumsum()-1-(n-1)//2],2]
xy = np.c_[cells//500-80,cells%500-80]+.5
base = surface()(xy)
road = layers['segment'].difference(sh.union_all([layers[k] for k in ('island','curb','sidewalk')]))
sel = sh.contains_xy(road.buffer(-.75),*xy.T) & (n>=5)
print('Paved cells checked', sel.sum(), 'median and P90 absolute discrepancy (m)',
      np.percentile(abs(z_med-base)[sel], [50,90]))
top = np.maximum.reduceat(xyz[order,2], n.cumsum()-n)
np.savez(out/'reference_check.npz', xy=xy, median=z_med-base, top=top-base, road=sel)
