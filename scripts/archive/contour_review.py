"""Photo overlays for each assembly using depth-tested Cycles ID passes."""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]/d) for d in ('measure', 'score')]
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import shutil

import cv2
import numpy as np

from assembly_audit import labels, read
from assembly_review import correspondence, table
from mcity.camera import view_files
from mcity.review import stem


def choose(observations, poses, center, limit=3):
    """Prefer large unclipped silhouettes, then a different viewing direction."""
    pool = []
    for key, (area, bounds, *_) in observations.items():
        a,b,c,d = bounds
        margin = min(a,b,1919-c,1199-d)
        weight = 1 if margin>8 else .3
        v = poses[key][:2,3]-center
        pool.append((area**.5*weight, key, bounds, v/max(.01,np.linalg.norm(v))))
    selected = []
    for _ in range(min(limit,len(pool))):
        def rank(row):
            separation = min((np.linalg.norm(row[3]-v) for v in selected),default=2)
            return row[0]*(.1+min(1,separation))
        i = max(range(len(pool)),key=lambda j:rank(pool[j]))
        _,key,(a,b,c,d),v = pool.pop(i)
        selected.append(v)
        h = min(1200,max(144,round(max((c-a)*.8,d-b)*1.38)))
        w = min(1920,max(h,round((c-a)*1.38)))
        x = max(0,min(1920-w,(a+c-w)//2))
        y = max(0,min(1200-h,(b+d-h)//2))
        yield key,x,y,w,h


def write_crops(folder, runs, versions, names, links, sample, jobs):
    def one(key):
        view = sample[key]
        path, hood, _ = view_files(view)
        drive = cv2.imread(str(path))
        drive[hood!=0] = 0
        ids = [labels(run,view) for run in runs]
        for name,index,x,y,w,h in jobs[key]:
            box = np.s_[y:y+h,x:x+w]
            p = folder/'crops'/f'{name}_{index}_'
            scale = min(1,640/max(h,w))
            def save(img, tag):
                if scale<1:
                    img = cv2.resize(img,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
                if not cv2.imwrite(str(p)+tag+'.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,94]):
                    raise IOError(p)
            save(drive[box],'drive')
            for i,tag in enumerate(versions):
                key_name = links[name] if i==0 else name
                mask = ((ids[i][box]==names[i].get(key_name,-1)) & (hood[box]==0)).astype('uint8')
                contours,_ = cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
                im = drive[box].copy()
                cv2.drawContours(im,contours,-1,[(211,62,255),(245,255,0)][i],
                                 max(1,round(1/scale)),cv2.LINE_AA)
                save(im,tag)
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one,jobs))


def changes(out, previous, versions, links, scores):
    """Use matched physical names even when the road mesh is retriangulated."""
    old,new = [{r['object']:r for r in table(folder/'instances.csv')} for folder in (previous,out)]
    with (out/'placements.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['assembly','prior_assembly','kind','variant','dx_mm','dy_mm','dz_mm',
                         'z_rotation_change_ccw_deg','top_change_mm','bottom_change_mm',
                         *(v+'_within_5px' for v in versions),'scored_views','largest_area_px'])
        for name in sorted(links):
            key = links[name]
            if not key:
                b,after = new[name],scores[-1][name]
                writer.writerow([name,'',b['kind'],b['variant'],*(['']*7),
                                 after['within_5px'],after['views'],after['largest_area_px']])
                continue
            a,b = old[key],new[name]
            def mm(axis):
                return round((float(b[axis])-float(a[axis]))*1000,1)
            yaw = (float(b['yaw_deg'])-float(a['yaw_deg'])+180)%360-180
            before,after = scores[0][key],scores[1][name]
            writer.writerow([name,key,b['kind'],b['variant'],mm('x'),mm('y'),mm('z'),
                             round(yaw,2),mm('max_z'),mm('min_z'),before['within_5px'],
                             after['within_5px'],after['views'],after['largest_area_px']])


def review(out, runs, scans, versions, previous):
    sample = read(runs[0]/'rendered.json')
    if sample!=read(runs[1]/'rendered.json'):
        raise ValueError('The camera manifests must match')
    # Each pass numbers its own objects. A newly surveyed assembly has
    # no prior silhouette, even if its numeric ID existed in both passes.
    manifests = [read(run/'assemblies.json') for run in runs]
    ids = [{name:i for i,name in enumerate(rows)} for rows in manifests]
    names = manifests[-1]
    folder = out/'contours'
    (folder/'crops').mkdir(parents=True,exist_ok=True)
    poses = {stem(view):np.asarray(view['pose']) for view in sample}
    with (out/'instances.csv').open() as f:
        centers = {r['assembly']:np.array([float(r['x']),float(r['y'])]) for r in csv.DictReader(f)}
    # Graded surface components can change order after triangulation.
    links = correspondence(table(out/'instances.csv'),table(previous/'instances.csv'))
    if set(centers)!=set(names[1:]) or set(links.values())!=set(manifests[0][1:]):
        raise ValueError('Unmatched previous assemblies or stale inventory')
    # The west rail was split either side of the opening. Both pieces
    # have the same prior outline. Other additions have no predecessor.
    if 'guardrail_008' in centers and 'guardrail_008' not in ids[0] and 'guardrail_004' in ids[0]:
        links.update(guardrail_004='guardrail_004',guardrail_008='guardrail_004')
    for name in names[1:]:
        links.setdefault(name,'')
    with (folder/'correspondence.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(versions[::-1])
        writer.writerows(sorted(links.items()))
    data = read(scans[-1]/'visible.json')
    scores = []
    for run,scan,tag in zip(runs,scans,versions):
        shutil.copyfile(run/'settings.json',folder/f'{tag}_settings.json')
        shutil.copyfile(scan/'contours.csv',folder/f'{tag}_edges.csv')
        with (scan/'contours.csv').open() as f:
            scores.append({r['assembly']:r for r in csv.DictReader(f)})
    shutil.copyfile(runs[0]/'rendered.json',folder/'sample.json')
    changes(out,previous,versions,links,scores)
    jobs = defaultdict(list)
    entries = []
    with (folder/'windows.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['assembly','stem','index','x','y','width','height'])
        for name in names[1:]:
            items = []
            shots = data[name]
            if name in ('hydrant_005','yield_sign_004') or name.startswith('impact_barrel_'):
                # Prefer July crops where hardware moved between surveys.
                shots = {k:v for k,v in shots.items() if k.startswith('g')} or shots
            for i,(k,x,y,w,h) in enumerate(choose(shots,poses,centers[name])):
                jobs[k].append((name,i,x,y,w,h))
                writer.writerow([name,k,i,x,y,w,h])
                items.append([k.replace('_cam',' · cam')+f' · {w} × {h} px',f'crops/{name}_{i}_',name])
            a,b = scores[0].get(links[name],{}).get('within_5px'),scores[1][name]['within_5px']
            delta = round((float(b)-float(a))*100,2) if a and b else None
            row = scores[-1][name]
            entries.append([name,items,delta,int(row['samples']),int(row['views'])])
    write_crops(folder,runs,versions,ids,links,{stem(v):v for v in sample},jobs)
    template = Path(__file__).with_name('detail_review.html').read_text()
    html = template.replace('__DATA__',json.dumps([versions,entries,True]))
    html = html.replace('Object details','Visible outlines').replace('Component review','Visible outlines')
    nav = ('<a href="../index.html">Component renders</a><a href="../placements.csv">Placements</a>'
           f'<a href="{versions[-1]}_edges.csv">Edge scores</a>')
    html = html.replace('<a href="contact.jpg">Contact sheet</a><a href="instances.csv">Inventory</a>',nav)
    (folder/'index.html').write_text(html)
    print(len(entries),'assemblies,',sum(len(j) for j in jobs.values()),'windows')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--previous',type=Path,required=True)
    parser.add_argument('--indices',nargs=2,type=Path,required=True)
    parser.add_argument('--scans',nargs=2,type=Path,required=True)
    parser.add_argument('--versions',nargs=2,required=True)
    args = parser.parse_args()
    review(args.out,args.indices,args.scans,args.versions,args.previous)
