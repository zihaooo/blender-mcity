"""Check the actual triangulated paint against bright strokes in the drive survey."""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

from mcity import ROOT, WORK
sys.path.insert(0,str(ROOT))
from components.roads.marking.model import MARKINGS
from components.roads.marking.stencils import place

PPM = 25
BOX_SCALE = .16161  # MAP metres per pixel of the submitted overview
TOLERANCE = .12


def polygons(path):
    data = np.load(path)
    ids = data['paint_ids']
    xy = data['xyz'][:,:2]
    tri = data['tri']
    for name in ('white','yellow'):
        take = ids == list(data['paint_names']).index(name)
        geom = sh.coverage_union_all(sh.polygons(xy[tri[take]]))
        sh.prepare(geom)
        yield geom


def score(photo, mesh):
    # Ignore the outside of the box. Count support in both directions
    # so covering the whole junction with paint cannot yield a good fit.
    def fraction(a,b):
        if not a.any() or not b.any():
            return 0.
        d = cv2.distanceTransform((~b).astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        return np.mean(d[a] <= PPM*TOLERANCE)
    coverage = fraction(photo,mesh)
    support = fraction(mesh,photo)
    f1 = 2*coverage*support/max(1.e-8,coverage+support)
    return np.round([coverage,support,f1],4).tolist()


def check(args):
    cv2.setNumThreads(1)
    survey = cv2.imread(str(args.survey))
    assert survey.shape[:2] == (416*PPM,247*PPM)
    prior, current = [list(polygons(p)) for p in (args.before_site,WORK/'site.npz')]
    for row in MARKINGS['stencils']:
        # A split at a lane edge or an overly coarse snap can erase strokes.
        legend = place(*row)
        assert legend.is_valid
        retained = current[0].intersection(legend).area / legend.area
        assert retained > .95, (row,retained)
        assert current[1].intersection(legend).area < .001, row

    rows = []
    for site in json.loads(args.sites.read_text()):
        if site.get('hardware') or (args.sites.name=='paint_sites.json' and site['id']==28):
            continue
        x,y = site['xy']
        w,h = np.ceil(np.array(site['box'][2:])*BOX_SCALE*PPM/2).astype(int)
        u,v = np.rint([(x+45)*PPM,(373-y)*PPM-1]).astype(int)
        # Compute contrast before cropping. Pale concrete has little
        # contrast and shadows can hide real markings.
        patch = survey[v-h-24:v+h+25,u-w-24:u+w+25].astype('f')
        b,_,r = cv2.split(patch)
        value = cv2.cvtColor(patch,cv2.COLOR_BGR2GRAY)
        contrast = value-cv2.GaussianBlur(value,(45,45),9)
        chroma = r-b
        yellow = (chroma-cv2.GaussianBlur(chroma,(45,45),9)>18)&(r>165)&(chroma>50)
        mask = yellow | ((contrast>17)&(b>145)&(value>168))
        mask = cv2.morphologyEx(mask.astype('uint8'),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3)))
        observed = mask[24:-24,24:-24].astype(bool)
        px,py = np.meshgrid(np.arange(u-w,u+w+1)/PPM-45,373-(np.arange(v-h,v+h+1)+1)/PPM)
        results = [score(observed,sh.contains_xy(white,px,py)|sh.contains_xy(gold,px,py))
                   for white,gold in (prior,current)]
        rows.append([site['id'],site['title'],int(observed.sum()),*results[0],*results[1]])
    with args.output.open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['id','name','photo_pixels']+[f'{k}_{v}' for k in ('prior','current')
                                                     for v in ('coverage','support','f1')])
        writer.writerows(rows)
    scores = np.array([r[3:] for r in rows])
    print(len(MARKINGS['stencils']),'stencils checked on mesh')
    print(len(rows),'boxes, mean coverage, support and F1 (prior then current)',scores.mean(axis=0).round(4))
    print('Lower F1', [r[0] for r in rows if r[5]>r[8]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sites',type=Path,default=ROOT/'layout/paint_sites.json')
    parser.add_argument('--survey',type=Path,default=WORK/'survey.png')
    parser.add_argument('--before-site',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    check(parser.parse_args())
