"""Registered crops and sign comparisons from paired Cycles/OptiX runs.
No RGB subtraction. Evaluate a common set of complete, readable panels.
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]/d) for d in ('measure', 'score')]
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from fit_crossing import SURVEY, axes, contour, corners, project, yellow
from mcity.camera import render_to_photo
from mcity.observe import patch
from object_views import photo

SCALE = 180   # samples per metre, common plane for both versions and the photo
SIZE = 306
SITE = json.loads((SURVEY/'site.json').read_text())
NAMES = ('drive', 'v6', 'v7')


def iou(a, b):
    return round(np.count_nonzero(a & b)/max(1, np.count_nonzero(a | b)), 4)


def shapes(image, target, low):
    # Reject the adjacent grass in daylight. On a backlit panel the threshold
    # falls with local exposure. Opening breaks narrow bridges into vegetation.
    smoothed = cv2.GaussianBlur(image,(5,5),.9)
    chroma = yellow(smoothed)
    h = 25 if low else 60
    mid = SIZE//2
    panel_green = smoothed[mid-h:mid+h,mid-54:mid+54,1]
    chroma[smoothed[:,:,1] < .63*np.percentile(panel_green,75)] = 0
    # Fill the keyline first. In sun the dark arrow tip can meet the outline.
    chroma = cv2.morphologyEx(chroma,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(7,7)))
    mask = cv2.morphologyEx(chroma, cv2.MORPH_OPEN,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    line = contour(mask, target)
    if line is None:
        return None
    hull = cv2.convexHull(line)
    blank = cv2.fillConvexPoly(np.zeros_like(mask),hull,1)
    m = cv2.moments(hull)
    center = np.array([m['m10'],m['m01']])/m['m00']
    # Remove the keyline. Segment the dark print relative to each panel's own
    # dynamic range, allowing both sunlit and deeply backlit plates.
    interior = cv2.distanceTransform(blank,cv2.DIST_L2,5) > .047*SCALE
    green = smoothed[:,:,1]
    dark, light = np.percentile(green[interior],[7,75])
    if light-dark < 18:
        return None
    ink = (green < dark*.53+light*.47) & interior
    # Shadow or dark vegetation can survive at the edge of the inferred panel.
    # Retain dark components that reach the central graphic area.
    n,labels,stats,centroids = cv2.connectedComponentsWithStats(ink.astype('u1'))
    keep = np.arange(1,n)
    distance = np.abs(centroids[keep]-center)
    extent = np.array([.245,.135] if low else [.212,.398])*SCALE
    good = (distance < extent).all(axis=1) & (stats[keep,cv2.CC_STAT_AREA] > .002*interior.sum())
    ink = np.isin(labels,keep[good])
    if not .055 < ink.sum()/interior.sum() < .57:
        return None
    # Translation only. Scale, rotation and the shape of the ink are never optimized.
    transform = np.column_stack((np.eye(2), SIZE/2-center))
    centered = cv2.warpAffine(ink.astype('u1'),transform,(SIZE,SIZE),flags=cv2.INTER_NEAREST)
    return blank.astype(bool),centered.astype(bool),center


def measure(v, images, item, low):
    x,y,az,hand,cfg = item
    cam = np.array(v['pose'])[:3,3]
    rear = (cam-[x,y,0]) @ axes(az)[0] < 0
    axis = cfg['arrow_deg'][int(rear)] if low else (cfg['rear_axis'] if rear else az)
    z = cfg['arrow_z'] if low else cfg['walker_z']
    f,r = axes(axis+180*int(rear))
    xy = np.array([x,y])+np.array(cfg['lean'])*(z-cfg['base_z'])/4.96
    center = np.r_[xy,z]+f*(.089 if low else .074)
    if (cam-center) @ f < .56*np.linalg.norm(cam-center):
        return 'oblique'
    poly = corners([*center[:2],axis,z,0,0],1,low)
    native = project(poly,v)
    if (native < 3).any() or (native > [1916,1196]).any():
        return 'clipped'
    if np.ptp(native[:,0]) < 48 or np.ptp(native[:,1]) < 34:
        return 'small'
    a,b = np.indices((SIZE,SIZE))
    uv = project(center + ((b.ravel()-SIZE/2)/SCALE)[:,None]*r
                 + ((SIZE/2-a.ravel())/SCALE)[:,None]*[0,0,1],v).reshape(SIZE,SIZE,2).astype('f')
    target = SIZE/2 + np.c_[(poly-center)@r, z-poly[:,2]]*SCALE
    parts = []
    for image, name in zip(images, NAMES):
        tile = cv2.remap(image,uv,None,cv2.INTER_LINEAR)
        masks = shapes(tile,target,low)
        if masks is None:
            return 'unresolved_'+name
        parts.append(masks)
    face, ink, c = parts[0]
    metrics = {}
    for key,(plate,print_mask,mid) in zip(NAMES[1:],parts[1:]):
        metrics[key] = dict(plate_iou=iou(face,plate),ink_iou=iou(ink,print_mask),
                            center_mm=round(float(np.linalg.norm(c-mid)*1000/SCALE),1))
    # Mirror right-pointing plaques only for the consensus display.
    stack = np.array([p[1] for p in parts])
    if low and (hand>0) != rear:
        stack = np.roll(stack[:,:,::-1],1,axis=2)
    return metrics, stack


def consensus(out, stacks):
    # Repeated mismatches are candidates for a model change. Isolated ones
    # (glare, partial occlusion or an uncertain boundary) get a much weaker vote.
    sheets = []
    for name in ('walker','arrow'):
        votes = np.mean(stacks[name],axis=0)
        row = []
        for label,field in zip(('Drive','v6','v7','Drive vs v7'),[*votes,votes[0]-votes[2]]):
            color = np.zeros((SIZE,SIZE,3),'u1')
            if label=='Drive vs v7':
                color[:] = np.array([36,30,24])+np.maximum(field,0)[:,:,None]*[24,120,215]+np.maximum(-field,0)[:,:,None]*[206,144,10]
            else:
                color[:] = np.array([36,30,24])+field[:,:,None]*[44,191,216]
            h = 92 if name=='walker' else 54
            tile = color[SIZE//2-h:SIZE//2+h,SIZE//2-94:SIZE//2+94]
            tile = cv2.resize(tile,None,fx=1.65,fy=1.65)
            tile = cv2.copyMakeBorder(tile,37,1,1,1,cv2.BORDER_CONSTANT,value=(36,30,24))
            cv2.putText(tile,label,(15,25),0,.62,(240,240,240),1,cv2.LINE_AA)
            row.append(tile)
        sheets.append(np.hstack(row))
    cv2.imwrite(str(out/'consensus.png'),np.vstack(sheets))


def paired(v, dirs):
    images = [photo(v)]
    c = v['cam']
    for folder in dirs:
        path = folder/f"g{v['g']:05}_cam{c}.png"
        img = render_to_photo(cv2.imread(str(path)),c)
        if c in (0,5):
            img[np.all(images[0]==0,axis=2)] = 0
        images.append(img)
    return images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    folders = args.prior,args.out
    a,b = [json.loads((d/'settings.json').read_text()) for d in folders]
    for k in ('engine','backend','samples','world','transform','max_bounces'):
        assert a[k] == b[k]
    assert (a['engine'],a['backend'])==('CYCLES','OPTIX')
    views = json.loads((args.out/'rendered.json').read_text())
    assert views == json.loads((args.prior/'rendered.json').read_text())
    dst = args.out/'review'
    dst.mkdir(exist_ok=True)
    entries, records = [],[]
    stacks = defaultdict(list)
    poles = SITE['solar_crossings']
    west,east = poles
    cabinets = [r for r in SITE['cabinets'] if len(r)>2]
    close = {(3936,2),(3945,2),(3189,1),(3975,5),(3179,0),(3204,5),(3955,1),(3189,2)}
    for v in views:
        images = paired(v,folders)
        g,c = v['g'],v['cam']
        def crop(group,title,xyz,height,note):
            uv = project(xyz,v)[0]
            if not ((uv>=0)&(uv<[1920,1200])).all():
                return
            idx = len(entries)+1
            extent = project(np.array(xyz)+np.array([[0,0,-height/2],[0,0,height/2]]),v)
            size = int(np.clip(abs(extent[0,1]-extent[1,1]),155,1100))
            entries.append(dict(number=idx,g=g,cam=c,pixels=size,xy=xyz[:2],title=title,
                                note=note,section=group))
            for label,img in zip(NAMES,images):
                block = patch(img,uv,size*4//3,size)
                assert cv2.imwrite(str(dst/f'{idx}_{label}.jpg'),block,[cv2.IMWRITE_JPEG_QUALITY,97])
        for side,pole in zip(('West','East'),poles):
            x,y,az,hand,cfg = pole
            target = [x,y,cfg['base_z']+2.57]
            camera = np.array(v['pose'])[:3,3]
            if (np.linalg.norm(camera-target)>22 or
                    (np.array(target)-camera)@np.array(v['pose'])[:3,2]<2):
                continue
            uv = project(target,v)[0]
            if not ((uv>=0)&(uv<[1920,1200])).all():
                continue
            degrees = np.degrees(np.arctan2(camera[0]-x,camera[1]-y))%360
            note = ('An exposed shaft connects the diamond to the solar mount.' if pole==west
                    else 'The side module above the diamond is visible from the other approach.')
            crop(side+' pole',f'{side} crossing · {degrees:.0f}°',target,6.43,
                 note+' The paired beacon lenses are unlit. Black margins mark cropped or masked areas.')
            if (g,c) in close:
                crop('Signs and beacons',side+' · pedestrian, beacon and arrow',[x,y,cfg['walker_z']-.32],2.22,
                     'Look at the stride, arrowhead, mounting angle and the rectangular lenses between the plates.')
                crop('Solar hardware',side+' · solar unit',[x,y,cfg['base_z']+4.67],1.56,note)
                crop('Bases and controls',side+' · pedestal and button',[x,y,cfg['base_z']+.74],2.02,
                     'The push button faces the path. The small instruction lettering remains unresolved.')
            for low,part in enumerate(('walker','arrow')):
                result = measure(v,images,pole,low)
                record = dict(g=g,cam=c,pole=side,part=part)
                if isinstance(result,str):
                    record['exclude'] = result
                else:
                    scores,stack = result
                    record.update(scores)
                    stacks[part].append(stack)
                records.append(record)
        for x,y,cfg in cabinets:
            xyz = [x,y,cfg['sill']+.59]
            pc = (np.array(xyz)-np.array(v['pose'])[:3,3])@np.array(v['pose'])[:3,:3]
            if 2 < pc[2] < 15 and abs(pc[0])<pc[2]*.85:
                crop('Cabinets','East · vented cabinet' if cfg['door'] else 'West · strapped cabinet',xyz,2.25,
                     'The cabinet is an independent assembly. The slab, lid and hardware differ between sides.')
    entries.sort(key=lambda x:['West pole','Signs and beacons','Solar hardware','Bases and controls',
                               'East pole','Cabinets'].index(x['section']))
    # Keep the original file ids while presenting the entries by part.
    for i,entry in enumerate(entries):
        entry['image_id'] = entry['number']
        entry['number'] = i+1
        if i==0 or entry['section']!=entries[i-1]['section']:
            entry['group'] = entry['section']
    template = Path(__file__).with_name('roadside_review.html')
    page = template.read_text().replace('v4','v6').replace('v5','v7')
    page = page.replace("'review/'+number","'review/'+x.image_id")
    page = page.replace('Model review','Crossing review').replace('__ENTRIES__',json.dumps(entries))
    (args.out/'review.html').write_text(page)
    consensus(args.out,stacks)
    np.savez_compressed(args.out/'masks.npz', **{k:np.array(v) for k,v in stacks.items()})
    scores = {}
    for part in ('walker','arrow'):
        rows = [r for r in records if r['part']==part and 'exclude' not in r]
        scores[part] = dict(count=len(rows))
        for tag in NAMES[1:]:
            scores[part][tag] = {k:round(float(np.median([r[tag][k] for r in rows])),4)
                                 for k in rows[0][tag]}
    data = dict(medians=scores,records=records,crops=entries,
                sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (template,Path(__file__),Path(__file__).with_name('fit_crossing.py'))})
    (args.out/'comparison.json').write_text(json.dumps(data,indent=2))
    print(len(entries),'crops',scores)


if __name__ == '__main__':
    main()
