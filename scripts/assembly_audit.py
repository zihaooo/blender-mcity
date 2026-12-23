"""Check visible parts of every assembly against matching native photo pixels.

Render --assembly-pass first. The ID image encodes the visible front surface.
Use --run to require a corresponding edge in an ordinary render or
--all-boundaries to screen the visible ID contours directly.
This is a screening measurement. Shadows and intervening objects can create
or hide edges. Never delete or move an instance on this score alone.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import partial
import json
from pathlib import Path

import cv2
import numpy as np

from mcity.camera import view_camera, view_files, warp_grid
from mcity.review import stem


def read(path):
    return json.loads(path.read_text())


def labels(path, view):
    img = cv2.imread(str(path/(stem(view)+'.png')))
    if img is None or tuple(img.shape[1::-1]) != tuple(view['pinhole'][:2]):
        raise ValueError(stem(view))
    grid = warp_grid(view['cam'], view_camera(view))
    b,g,r = cv2.split(cv2.remap(img, grid, None, cv2.INTER_NEAREST))
    return ((r//17).astype('uint16') + 16*(g//17) + 256*(b.astype('uint16')//17))


def edges(img):
    # Local contrast gradients are less sensitive to the different sun positions.
    return cv2.Canny(cv2.GaussianBlur(img,(7,7),1.6),25,65,L2gradient=True)


def measure(view, indices, native, count, movable=()):
    key = stem(view)
    ids = labels(indices,view)
    if ids.max() >= count:
        raise ValueError(f'Assembly index outside manifest in {key}')
    if native:
        photo, render = (cv2.imread(str(native/(key+s)),0) for s in ['.jpg','_render.jpg'])
    else:
        path, hood, _ = view_files(view)
        photo = cv2.imread(str(path),0)
        photo[hood!=0] = 0
        # Movable work-zone equipment is placed for the July drive.
        if view.get('drive')=='n24':
            ids[np.isin(ids,movable)] = 0
    # Ignore hood, borders, and transparent sky. Preserve actual occlusions.
    mask = cv2.erode((photo>1).astype('uint8'),np.ones((7,7),'uint8')).astype(bool)
    mask[:4]=mask[-4:]=False
    mask[:,:4]=mask[:,-4:]=False
    ids[~mask]=0
    contour = ((cv2.dilate(ids,None)!=ids)|(cv2.erode(ids,None)!=ids)) & (ids>0)
    if native:
        response = cv2.dilate(edges(render),np.ones((5,5),'uint8'))>0
    real = edges(photo)
    real[~mask]=0
    d = cv2.distanceTransform(255-real,cv2.DIST_L2,5)
    yy,xx = np.nonzero(contour)
    k = ids[yy,xx]
    pixels = np.bincount(ids.ravel(),minlength=count)
    lo,hi = np.full((2,count),3000),np.zeros((2,count),int)
    for axis,v in enumerate([xx,yy]):
        np.minimum.at(lo[axis],k,v)
        np.maximum.at(hi[axis],k,v)
    # Histograms can be pooled without averaging per-view medians.
    take = response[yy,xx] if native else slice(None)
    code = np.minimum(np.rint(d[yy,xx][take]),31).astype(int)
    bins = np.bincount(k[take]*32+code,minlength=count*32).reshape(count,32)
    out = []
    for i in np.flatnonzero((pixels>=16)&((hi-lo).max(axis=0)>=6)):
        out.append((int(i),int(pixels[i]),[*lo[:,i].tolist(),*hi[:,i].tolist()],bins[i]))
    return key,out


def stats(bins):
    n = int(bins.sum())
    if not n:
        return [0,None,None]
    return [n,int(np.searchsorted(bins.cumsum(),(n+1)//2)),round(float(bins[:6].sum()/n),4)]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--indices',type=Path,required=True)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run',type=Path)
    mode.add_argument('--all-boundaries',action='store_true',
                      help='Measure every visible ID edge against the native photo, without filtering by a beauty render')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--threads',type=int,default=9)
    args=ap.parse_args()
    sample=read(args.indices/'rendered.json')
    def scene(folder):
        return {k:v for k,v in read(folder/'settings.json')['sha256'].items() if k.endswith('.blend')}
    if args.run:
        assert sample == read(args.run/'rendered.json')
        assert scene(args.run) and scene(args.run)==scene(args.indices)
    names=read(args.indices/'assemblies.json')
    cv2.setNumThreads(1)
    for c,rig in {(v['cam'],view_camera(v)) for v in sample}:
        warp_grid(c,rig)
    totals=np.zeros((len(names),32),int)
    observations={n:{} for n in names[1:]}
    movable=[i for i,n in enumerate(names) if n.startswith(
        ('drum_', 'cone_', 'construction_', 'pail_', 'sandbag_')) or n=='stop_sign_002']
    worker=partial(measure,indices=args.indices,native=args.run/'native' if args.run else None,
                   count=len(names),movable=movable)
    with ThreadPoolExecutor(args.threads) as pool:
        for key,rows in pool.map(worker,sample):
            for i,pixels,box,hist in rows:
                totals[i]+=hist
                observations[names[i]][key]=[pixels,box,*stats(hist)]
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'visible.json').write_text(json.dumps(observations,separators=(',',':')))
    with (args.out/'contours.csv').open('w',newline='') as f:
        table=csv.writer(f)
        table.writerow(['assembly','views','largest_area_px','samples','median_px_capped_31','within_5px'])
        for i,name in enumerate(names[1:],1):
            shots=observations[name]
            table.writerow([name,len(shots),max((a[0] for a in shots.values()),default=0),*stats(totals[i])])
    print('Assemblies',len(observations),'with measurable contours',int((totals.sum(1)>0).sum()))


if __name__=='__main__':
    main()
