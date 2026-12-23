"""Check dark graphics in fixed, calibrated windows on the front of each sign.

Use one designated view per board (the first in component_views.json).
Keep the same projected evaluation area across all three images. A mask
overlap score therefore reflects both shape and registration.
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from mcity import ROOT
from mcity.camera import project, view_camera
from mcity.review import stem


def plates(site):
    count = Counter()
    widths = iter(site['chevron_width_in'])
    for x,y,az,z,kind in site['posted_signs']:
        if kind in ('both','chevron'):
            count[kind] += 1
            w = next(widths) if kind=='chevron' else 48
            h = w+6 if kind=='chevron' else 24
            yield f'{kind}_sign_{count[kind]:03}',w*.0254,h*.0254,0,0
    for x,y,az,kind,z,size,roll,pitch in site['work_signs']:
        if kind!='stand':
            count[kind] += 1
            yield f'construction_{kind}_{count[kind]:03}',size,size,roll,pitch


def mask(image,region):
    # The coloured field has high red-channel intensity. Threshold each
    # frame independently to reduce the effect of exposure and dark backs.
    red = cv2.GaussianBlur(image[:,:,2],(3,3),.65)
    thresh,_ = cv2.threshold(red[region],0,255,cv2.THRESH_OTSU)
    return (red<=thresh)&region


def compare(out):
    site = json.loads((ROOT/'layout/placements/site.json').read_text())
    views = {stem(v):v for v in json.loads((out/'sample.json').read_text())}
    with (out/'objects.csv').open() as file:
        objects = {r['object']:r for r in csv.DictReader(file)}
    windows = {}
    with (out/'windows.csv').open() as file:
        for row in csv.DictReader(file):
            if row['index']=='0':
                windows[row['assembly']]=row
    stats,checks = [],[]
    for name,w,h,roll,pitch in plates(site):
        if name not in windows:
            continue
        box = windows[name]
        v = views[box['stem']]
        face = objects[name+'_face']
        center = np.array([float(face[k]) for k in 'xyz'])
        yaw,r,t = np.deg2rad([float(objects[name]['yaw_deg']),roll,pitch])
        normal = np.array([np.cos(yaw),np.sin(yaw),0])
        right = np.array([-np.sin(yaw),np.cos(yaw),0])
        up = np.array([0,0,1])
        u = np.cos(r)*right+np.sin(r)*up
        b = np.cos(t)*(np.cos(r)*up-np.sin(r)*right)+np.sin(t)*normal
        if name.startswith('construction_'):
            # Central diamond excluding the border and corner pockets.
            corners = np.array([[0,.41],[.41,0],[0,-.41],[-.41,0]])*np.sqrt(2)
        else:
            corners = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*.425
        xyz = center+corners@np.stack([w*u,h*b])
        uv,_ = project(xyz,np.asarray(v['pose']),v['cam'],view_camera(v))
        uv -= [int(box['x']),int(box['y'])]
        region = np.zeros((int(box['height']),int(box['width'])),np.uint8)
        cv2.fillConvexPoly(region,np.rint(uv).astype(np.int32),1)
        fields = [mask(cv2.imread(str(out/'crops'/f'{name}_0_{tag}.jpg')),region>0)
                  for tag in ('drive','v12','v13')]
        photo = fields[0]
        scores = [round(float((photo&m).sum()/max(1,(photo|m).sum())),4) for m in fields[1:]]
        stats.append([name,box['stem'],*scores])
        tiles = []
        scale = min(155/region.shape[1],125/region.shape[0])
        for field in fields:
            image = cv2.resize((region*95+field*160).astype(np.uint8),None,fx=scale,fy=scale)
            tile = np.zeros((125,155),np.uint8)
            y,x = (125-len(image))//2,(155-image.shape[1])//2
            tile[y:y+len(image),x:x+image.shape[1]] = image
            tiles.append(tile)
        label = np.full((22,465),28,np.uint8)
        cv2.putText(label,f'{name}   {scores[0]:.2f}   {scores[1]:.2f}',(6,16),0,.5,240,1,cv2.LINE_AA)
        checks.append(np.vstack([label,np.hstack(tiles)]))
    with (out/'symbols.csv').open('w',newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['assembly','view','v12_iou','v13_iou'])
        writer.writerows(stats)
    if len(checks)%2:
        checks.append(np.zeros_like(checks[0]))
    cv2.imwrite(str(out/'symbols.png'),np.vstack([np.hstack(checks[i:i+2]) for i in range(0,len(checks),2)]))
    values = np.array([row[-2:] for row in stats])
    print('Median symbol overlap',np.median(values,axis=0),'improved',sum(values[:,0]<values[:,1]),'of',len(values))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    compare(parser.parse_args().output)

