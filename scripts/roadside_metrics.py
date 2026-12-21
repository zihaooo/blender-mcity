"""Measure local edge agreement on matched photo, prior and revised camera crops.

The central region is fixed for each triplet. This is sensitive to background,
lighting and unmodelled text. Avoid interpreting it as object detection recall.
"""
import argparse
import csv
import json
from pathlib import Path
import cv2
import numpy as np


def edges(path):
    im = cv2.imread(str(path),0)
    if im is None:
        raise ValueError(path)
    # A small blur suppresses individual samples in the four-sample renders.
    e = cv2.Canny(cv2.GaussianBlur(im,(5,5),1.2),40,95,L2gradient=True)>0
    return e,cv2.distanceTransform((~e).astype('uint8'),cv2.DIST_L2,5)


def agreement(a,b,tol):
    ea,da = a
    eb,db = b
    h,w = ea.shape
    # Use the same 2:3 portrait box for upright objects in all three crops.
    region = np.s_[h//10:h-h//10,w//4:w-w//4]
    def fraction(distance,pixels):
        values = distance[region][pixels[region]]
        return np.count_nonzero(values<=tol)/max(len(values),1)
    recall = fraction(db,ea)
    precision = fraction(da,eb)
    return 2*recall*precision/max(recall+precision,1e-9)


def score(folder,tolerance):
    file=folder/'versions.json'
    prior,latest=json.loads(file.read_text()) if file.exists() else ['v4','v5']
    rows = []
    sample = json.loads((folder/'rendered.json').read_text())
    for view in sample:
        for crop in view['crops']:
            n = crop['number']
            a,b,c = [edges(folder/'review'/f'{n}_{tag}.jpg') for tag in ['drive',prior,latest]]
            old,new = [agreement(a,source,tolerance) for source in (b,c)]
            rows.append(dict(number=n,object=crop['label'],g=view['g'],cam=view['cam'],
                             x=crop['xy'][0],y=crop['xy'][1],**{prior:round(old,5),latest:round(new,5)},
                             change=round(new-old,5)))
    rows.sort(key=lambda r:r['number'])
    with (folder/'edges.csv').open('w') as stream:
        out = csv.DictWriter(stream,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    def summary(items):
        old,new = np.array([[r[prior],r[latest]] for r in items]).T
        return dict(crops=len(items),improved=int((new>old).sum()),**{prior+'_median':float(np.median(old)),
                    latest+'_median':float(np.median(new))},median_pair_change=float(np.median(new-old)))
    result = dict(tolerance_px=tolerance,reported=summary(rows[:25]),additional=summary(rows[25:]),
                  all=summary(rows))
    (folder/'metrics.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--tolerance',type=float,default=5.)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    score(args.folder,args.tolerance)
