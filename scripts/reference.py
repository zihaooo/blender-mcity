"""Registration and checks only. Neither geometry nor colours feed the build."""
import sys

import cv2
import numpy as np
import shapely as sh

from mcity import ROOT
from mcity.ground import surface
from mcity.layout import surfaces, paint, outlines

folder = ROOT / 'references/E3_wd6copcol'
out = ROOT / 'eval/stage1' / sys.argv[1]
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
for color, polygons in [((30,215,255),outlines(layers)),
                        ((255,195,0),paint(layers).values())]:
    for geometry in polygons:
        for line in sh.get_parts(geometry.boundary):
            xy = np.array(line.coords)
            uv = np.rint(xy @ to_pixel[:,:2].T + to_pixel[:,2]).astype('i')
            cv2.polylines(photo,[uv], False,color,1,cv2.LINE_AA)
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
