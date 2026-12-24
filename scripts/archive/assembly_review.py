"""Join inventory, Blender visibility samples and the paired native camera grids.

For long runs a frame can only cover part of the assembly. The shot is then
centred on the visible geometry, rather than the parent's often distant pivot.
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]/d) for d in ('measure', 'score')]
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
from mcity import ROOT
from mcity.camera import project, view_camera, view_files
from mcity.review import instant, stem
from object_views import diverse


def ranked(item, views, masks, assembly, observed, by_stem):
    mid = np.add(item['low'],item['high'])*.5
    extent = np.subtract(item['high'],item['low'])
    candidates = []
    for i, points in item['visible']:
        view = views[i]
        c = view['cam']
        intrinsics = view_camera(view)(c)
        mask = masks.get((view.get('drive', 'fns'), c))
        pose = np.asarray(view['pose'])
        xyz = np.asarray(points)
        offset = pose[:3,3]-mid
        pc = (xyz-pose[:3,3])@pose[:3,:3]
        uv = cv2.projectPoints(pc,np.zeros(3),np.zeros(3),*intrinsics)[0][:,0]
        good = ((uv>2)&(uv<[1917,1197])).all(axis=1)
        if mask is not None:
            u,v = uv[good].round().astype(int).T
            good[good] = mask[v,u]==0
        count = int(good.sum())
        if not count:
            continue
        uv = uv[good]
        size = np.ptp(uv,axis=0)
        ppm = intrinsics[0][0,0]/max(1,np.linalg.norm(offset))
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
        candidates.append(dict(g=view['g'],key=instant(view),stem=stem(view),cam=c,score=round(float(score),2),
                               az=round(float(np.degrees(np.arctan2(*offset[:2]))%360),1),
                               hits=count,ppm=round(float(ppm),2),box=[int(x),int(y),w,h]))
    if observed:
        by_name = {r['stem']: r for r in candidates}
        # Rank actual visible footprints, including partial views that all
        # 48 rays missed. Keep the angle diversity and sign-facing prior.
        for key,(pixels,bounds,n,median,within) in observed.items():
            view = by_stem[key]
            row = by_name.get(key)
            if row is None:
                offset = np.array(view['pose'])[:3,3]-mid
                ppm = view_camera(view)(view['cam'])[0][0,0]/max(1,np.linalg.norm(offset))
                row = dict(g=view['g'],key=instant(view),stem=key,cam=view['cam'],
                           az=round(float(np.degrees(np.arctan2(*offset[:2]))%360),1),
                           hits=0,ppm=round(float(ppm),2),score=0.)
                candidates.append(row)
            x0,y0,x1,y1 = bounds
            margin = min(x0,y0,1919-x1,1199-y1)
            h = min(1200,max(125,int(max(y1-y0,(x1-x0)*.75)*1.34)))
            w = h*4//3
            x,y = np.clip([(x0+x1-w)//2,(y0+y1-h)//2],0,[1920-w,1200-h])
            score = np.sqrt(pixels)*(.36+.64*min(1,margin/(.07*h)))
            row.update(box=[int(x),int(y),w,h],pixels=pixels,
                       score=round(float(.62*row['score']+score),2))
        candidates = [c for c in candidates if c.get('pixels')]
    return diverse(candidates,4)


def closeups(row,observed,by_stem):
    """Find close views of the top and base even if the rest is out of frame."""
    kind = row['kind']
    if kind not in ('lamp','globe','signal_pole','utility_pole','solar_crossing'):
        return []
    x,y,z = [float(row[k]) for k in 'xyz']
    top = float(row['max_z'])
    choices=[]
    for label,lo,hi in [('Base',z-.05,z+1.04),('Top',top-(1.8 if kind=='lamp' else .9),top)]:
        best=None
        for key,(pixels,(x0,y0,x1,y1),*_) in observed.items():
            v=by_stem[key]
            p=np.array([[x,y,lo],[x,y,hi],[x,y,(lo+hi)*.5]])
            uv,d=project(p,np.asarray(v['pose']),v['cam'],view_camera(v))
            if min(d)<1.7 or np.min(uv)<5 or (uv>[1914,1194]).any():
                continue
            u,w=uv[2]
            if not (x0-13<u<x1+13 and y0-13<w<y1+13):
                continue
            span=np.linalg.norm(uv[0]-uv[1])
            if span<38:
                continue
            h=min(980,int(span*(1.87 if label=='Top' and kind!='globe' else 1.39)))
            width=h*4//3
            a,b=np.clip([int(u-width/2),int(w-h/2)],0,[1920-width,1200-h])
            score=span*min(1,pixels/(span*11))
            if best is None or score>best['score']:
                best=dict(g=v['g'],cam=v['cam'],key=instant(v),stem=key,
                          detail=label,score=round(float(score),2),box=[int(a),int(b),width,h])
        if best:
            choices.append(best)
    return choices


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
    p.add_argument('--contours',type=Path,help='Directory with assembly_audit.py results')
    for label in ('inventory','old-inventory','prior','current','visibility','crossing'):
        p.add_argument('--'+label,required=True,type=Path)
    args = p.parse_args()
    current, previous = f'v{args.version}', f'v{args.version-1}'
    views = json.loads((args.current/'rendered.json').read_text())
    assert views == json.loads((args.prior/'rendered.json').read_text())
    folder = args.inventory
    hits = json.loads(args.visibility.read_text())
    masks = {}
    for view in views:
        key = (view.get('drive', 'fns'), view['cam'])
        if view['cam'] in (0,5) and key not in masks:
            masks[key] = view_files(view)[1]
    new = table(folder/'instances.csv')
    assert set(hits)=={r['object'] for r in new}
    links = correspondence(new,table(args.old_inventory/'instances.csv'))
    with (folder/'correspondence.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow([current,previous])
        writer.writerows((name,links.get(name,'')) for name in sorted(hits))
    assemblies = {r['object']:r for r in new}
    observations = json.loads((args.contours/'visible.json').read_text()) if args.contours else {}
    scores = {r['assembly']:r for r in table(args.contours/'contours.csv')} if args.contours else {}
    if args.contours:
        assert set(observations)==set(scores)==set(hits)
    by_stem={stem(v):v for v in views}
    pairs = {k:ranked(v,views,masks,assemblies[k],observations.get(k),by_stem)
             for k,v in hits.items()}
    for k,row in assemblies.items():
        pairs[k].extend(closeups(row,observations.get(k,{}),by_stem))
    (folder/'sightlines.json').write_text(json.dumps(pairs,indent=1))
    shots = defaultdict(list)
    for name,items in pairs.items():
        for i,frame in enumerate(items):
            shots[frame['stem']].append((f'{name}_{i}',frame['box']))
    crops = folder/'crops'
    crops.mkdir(exist_ok=True)

    def write_group(key):
        src = key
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
        row['audit']=scores.get(name)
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
