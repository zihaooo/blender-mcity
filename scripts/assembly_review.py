"""Join inventory, Blender visibility samples and the paired native camera grids.

For long runs a frame can only cover part of the assembly. The shot is then
centred on the visible geometry, rather than the parent's often distant pivot.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

from catalogue import table
from mcity import DRIVE, ROOT
from mcity.camera import calibration
from object_views import diverse


def ranked(item, views, intrinsics, hood, assembly):
    mid = np.add(item['low'],item['high'])*.5
    extent = np.subtract(item['high'],item['low'])
    candidates = []
    for i, points in item['visible']:
        view = views[i]
        c = view['cam']
        pose = np.asarray(view['pose'])
        xyz = np.asarray(points)
        offset = pose[:3,3]-mid
        pc = (xyz-pose[:3,3])@pose[:3,:3]
        uv = cv2.projectPoints(pc,np.zeros(3),np.zeros(3),*intrinsics[c])[0][:,0]
        good = ((uv>2)&(uv<[1917,1197])).all(axis=1)
        if c in hood:
            u,v = uv[good].round().astype(int).T
            good[good] = hood[c][v,u]==0
        count = int(good.sum())
        if not count:
            continue
        uv = uv[good]
        size = np.ptp(uv,axis=0)
        ppm = intrinsics[c][0][0,0]/max(1,np.linalg.norm(offset))
        span = size.max()
        h = int(np.clip(max(span*1.52,extent.max()*ppm*1.35),175,1000))
        w = h*4//3
        center = (uv.min(axis=0)+uv.max(axis=0))/2
        x,y = np.clip(np.round(center-[w/2,h/2]),0,[1920-w,1200-h]).astype(int)
        # Prefer a large, broad visible footprint. For example, choose a
        # sign face before a perfectly visible pole viewed edge on.
        score = (min(span,800)+min(size.min(),400)+6)*np.sqrt(count/48)
        score *= 1/(1+max(0,extent.max()*ppm-860)/550)
        # Avoid an edge-of-frame object when a centred view is available.
        margin = np.minimum(uv,[1919,1199]-uv).min()
        score *= .25+.75*min(1,margin/(.12*h))
        if assembly['collection'].startswith('traffic_sign/') and assembly['kind'].endswith('_sign'):
            yaw = np.radians(float(assembly['yaw_deg']))
            face = offset[:2] @ [np.cos(yaw),np.sin(yaw)] / max(.1,np.linalg.norm(offset[:2]))
            score *= .45+max(0,face)
        candidates.append(dict(g=view['g'],cam=c,score=round(float(score),2),
                               az=round(float(np.degrees(np.arctan2(*offset[:2]))%360),1),
                               hits=count,ppm=round(float(ppm),2),box=[int(x),int(y),w,h]))
    return diverse(candidates,4)


def correspondence(new,old):
    links = {}
    for kind in {x['kind'] for x in new}:
        a,b = [[x for x in rows if x['kind']==kind] for rows in (new,old)]
        if not b:
            continue
        def coords(rows):
            return np.array([[float(r[k]) for k in 'xyz'] for r in rows])
        distance = np.linalg.norm(coords(a)[:,None]-coords(b)[None],axis=2)
        for i,j in zip(*linear_sum_assignment(distance)):
            links[a[i]['object']] = b[j]['object']
    return links


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version',type=int,default=7)
    for label in ('inventory','old-inventory','prior','current','visibility','crossing'):
        p.add_argument('--'+label,required=True,type=Path)
    args = p.parse_args()
    current, previous = f'v{args.version}', f'v{args.version-1}'
    views = json.loads((args.current/'rendered.json').read_text())
    assert views == json.loads((args.prior/'rendered.json').read_text())
    folder = args.inventory
    hits = json.loads(args.visibility.read_text())
    masks = {v['cam']:cv2.imread(str(DRIVE/v['base']/f"ego_masks/{v['cam']}.png"),0)
             for v in views[:5] if v['cam'] in (0,5)}
    intrinsics = {v['cam']:calibration(v['cam']) for v in views[:5]}
    new = table(folder/'instances.csv')
    assert set(hits)=={r['object'] for r in new}
    links = correspondence(new,table(args.old_inventory/'instances.csv'))
    with (folder/'correspondence.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow([current,previous])
        writer.writerows((name,links.get(name,'')) for name in sorted(hits))
    assemblies = {r['object']:r for r in new}
    pairs = {k:ranked(v,views,intrinsics,masks,assemblies[k]) for k,v in hits.items()}
    (folder/'sightlines.json').write_text(json.dumps(pairs,indent=1))
    shots = defaultdict(list)
    for name,items in pairs.items():
        for i,frame in enumerate(items):
            shots[frame['g'],frame['cam']].append((f'{name}_{i}',frame['box']))
    crops = folder/'crops'
    crops.mkdir(exist_ok=True)

    def write_group(key):
        g,c = key
        src = f'g{g:05}_cam{c}'
        for tag,path,file in [('drive',args.current,src),(previous,args.prior,src+'_render'),
                              (current,args.current,src+'_render')]:
            frame = cv2.imread(str(path/'native'/(file+'.jpg')))
            if frame is None:
                raise FileNotFoundError(path/'native'/(file+'.jpg'))
            for stem,(x,y,w,h) in shots[key]:
                assert cv2.imwrite(str(crops/f'{stem}_{tag}.jpg'),frame[y:y+h,x:x+w],
                                   [cv2.IMWRITE_JPEG_QUALITY,95])

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write_group,shots))
    roots,parts = [],defaultdict(list)
    for row in table(folder/'objects.csv'):
        if row['object']==row['assembly']:
            roots.append(row)
        else:
            parts[row['assembly']].append([row[key] for key in
                ('object','collection','material','data_users','faces','source','data','legend')])
    crossing = json.loads((args.crossing/'comparison.json').read_text())['crops']
    for row in roots:
        name = row['object']
        row.update(children=parts[name],old=links.get(name,'new'),views=[],pairs=pairs.get(name,[]))
        if row['kind'] in ('cabinet','solar_crossing'):
            same = [x['number'] for x in crossing if np.linalg.norm(
                np.subtract(x['xy'],[float(row['x']),float(row['y'])]))<.05]
            row['pilot'] = same[0] if same else None
    page = Path(__file__).with_name('catalogue.html').read_text()
    page = page.replace('v6',current).replace('v5',previous).replace(previous+'/objects.csv',
        os.path.relpath(args.old_inventory/'objects.csv',folder))
    page = page.replace('__OBJECTS__',os.path.relpath(args.crossing,folder))
    page = page.replace('__RUN__',os.path.relpath(args.current,folder))
    page = page.replace('__ROOT__',os.path.relpath(ROOT,folder))
    page = page.replace('__LIBRARY__',json.dumps(roots,separators=(',',':')).replace('</','<\\/'))
    (folder/'index.html').write_text(page)
    print(sum(map(len,pairs.values())), 'registered triplets.',len(shots),'cameras.')
    print('No visible samples', [k for k,v in pairs.items() if not v])


if __name__=='__main__':
    main()
