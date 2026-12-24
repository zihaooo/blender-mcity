"""Measure R1-1 plates on a rectified metric grid, excluding hood pixels."""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from mcity import ROOT
from mcity.camera import project, render_to_photo
from mcity.ground import surface
from mcity.observe import choose, index, photo


def grid(x,y,h,bearing,base):
    # Pixel pitch 4 mm, at the sign's front rather than the post axis.
    a = np.deg2rad(bearing)
    z,u = np.indices((320,320)) - 159.5
    return np.stack((x+.029*np.sin(a)-u*.004*np.cos(a),
                     y+.029*np.cos(a)+u*.004*np.sin(a),base+h-.004*z),-1)


def bounds(a):
    b,g,r = cv2.split(a.astype(float))
    mask = ((r > g*1.43) & (r > b*1.17) & (r>55)).astype('uint8')
    contours,_ = cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return
    contour = max(contours,key=cv2.contourArea)
    x,y,w,h = cv2.boundingRect(contour)
    if cv2.contourArea(contour)<.50*w*h or min(h,w)<128 or max(w,h)>245:
        return
    # Use the flat central part of the legend, away from the border and bolts.
    inner = a[y+h//4:y+h*3//4,x+w//24:x+w-w//24].astype(float)
    white = (inner[:,:,1] > inner[:,:,2]*.65) & (inner[:,:,1]>70)
    runs = np.where(white.mean(axis=1)>.14)[0]
    if len(runs)<10:
        return
    return np.array([4*w,4*h,4*(np.percentile(runs,99)-np.percentile(runs,1)+1)])


def measure(out, earlier=None, current=None):
    dtm = surface()
    views,poses,cams = index()
    site = json.loads((ROOT/'layout/placements/site.json').read_text())
    stops = [r for r in site['posted_signs'] if r[-1].startswith('stop') and r[-1]!='stop_ahead']
    results, examples = [],[]
    comparison = {}
    if earlier and current:
        for v in json.loads((current/'rendered.json').read_text()):
            for crop in v['crops']:
                if crop['label'].startswith('stop'):
                    comparison[tuple(crop['xy'])] = v
    for x,y,bearing,h,kind in stops:
        floor = float(dtm(np.array([x,y])))
        plane = grid(x,y,h,bearing,floor)
        picks = list(choose([x,y,floor+h],bearing,9,size=1.3,reach=35))
        for i,uv,d,angle in picks:
            if np.cos(np.radians(angle-bearing))<.53:
                continue
            v=views[i]
            pixels = project(plane.reshape(-1,3),poses[i],cams[i])[0].reshape(320,320,2).astype('f')
            drive = cv2.remap(photo(i),pixels,None,cv2.INTER_LINEAR)
            size=bounds(drive)
            if size is not None:
                results.append([x,y,v['g'],v['cam'],'drive',*size])
        if (x,y) in comparison:
            v = comparison[x,y]
            g,c = v['g'],v['cam']
            i = next(i for i,r in enumerate(views) if (r['g'],r['cam'])==(g,c))
            pixels = project(plane.reshape(-1,3),poses[i],c)[0].reshape(320,320,2).astype('f')
            images = []
            for tag,folder in [('photo',None),('v5',earlier),('v6',current)]:
                im = photo(i) if not folder else render_to_photo(cv2.imread(str(folder/f'g{g:05}_cam{c}.png')),c)
                patch=cv2.remap(im,pixels,None,cv2.INTER_LINEAR)
                size=bounds(patch)
                if size is not None:
                    results.append([x,y,g,c,tag,*size])
                images.append(patch[32:288,32:288])
            examples.append(np.hstack(images))
    out.mkdir(exist_ok=True,parents=True)
    with (out/'stops.csv').open('w') as stream:
        writer=csv.writer(stream)
        writer.writerow('x y g camera source red_width_mm red_height_mm legend_height_mm'.split())
        writer.writerows(results)
    for tag in ('drive','photo','v5','v6'):
        rows = [r for r in results if r[4]==tag]
        if rows:
            print(tag,len(rows),'views',len(set(tuple(r[:2]) for r in rows)),'signs',np.median([r[-3:] for r in rows],axis=0))
    if examples:
        cv2.imwrite(str(out/'stops.jpg'),np.vstack(examples))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--earlier',type=Path)
    parser.add_argument('--current',type=Path)
    measure(**vars(parser.parse_args()))
