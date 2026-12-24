"""Select calibrated views, then compare the same native pixel windows in two builds."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import shutil

import cv2
import numpy as np
from mcity import ROOT, WORK, DRIVE, BACKBONE, n24
from mcity.camera import pinhole, project, render_to_photo, view_camera, view_files
from mcity.review import stem


def select(targets, out):
    # The normal review already contains both drives. Include named July
    # backbone close-ups omitted by S-iter, retaining their original rig poses.
    lookup = {stem(v): v for v in json.loads((WORK/'review.json').read_text())}
    survey = {stem(v): v for v in json.loads((WORK/'survey_views.json').read_text())}
    sample = []
    november = None
    for key in dict.fromkeys(k for keys in targets.values() for k in keys):
        if key in lookup:
            v = lookup[key]
        elif key.startswith('n24_g'):
            if november is None:
                november = dict(zip(*n24.poses(False),strict=True))
            g,cam = map(int,key[5:].split('_cam'))
            pose = november[g] @ n24.cam0_from_camera(cam)
            v = dict(g=g,cam=cam,drive='n24',pose=pose.tolist(),
                     file=str(n24.photo(g,cam).relative_to(n24.N24)),
                     pinhole=pinhole(cam,n24.calibration))
        else:
            v = survey[key]
            cam = v['cam']
            path = (BACKBONE/f"images/cam{cam}/{v['g']:05}.png").resolve()
            v.update(pinhole=pinhole(cam),base=str(path.parents[1].relative_to(DRIVE.resolve())),file=path.name)
        if (v['g']+(0 if v.get('drive')=='n24' else 2))%10==0:
            raise ValueError(f'Held out {key}')
        sample.append(v)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(sample))
    print(f'{len(sample)} distinct cameras for {len(targets)} assemblies')


def window(name,parts,v):
    # Restrict posted signs to their plates so a long support cannot shrink
    # the symbol. Include stand hardware and surroundings on temporary signs.
    focus = next((p for p in parts if p['object']==name+'_face'),None)
    if focus and '_sign_' in name:
        parts = [focus]
    lo = np.min([[float(p['min_'+a]) for a in 'xyz'] for p in parts],axis=0)
    hi = np.max([[float(p['max_'+a]) for a in 'xyz'] for p in parts],axis=0)
    center = (lo+hi)*.5
    if name.startswith('construction_') and focus:
        center = np.array([float(focus[a]) for a in 'xyz'])
    height = hi[2]-lo[2]
    ratio,pad = 1.,1.45
    if name.startswith('both_sign'):
        ratio,pad = 1.54,1.66
    elif name.startswith('chevron_sign'):
        ratio,pad = .89,1.32
    elif name.startswith('one_way_sign_'):
        ratio,pad = 2.45,1.78
    elif name.startswith('parking_main_sign_'):
        ratio,pad = 1.45,2.8
    elif name.startswith(('parking_sign_', 'stop_spencer_sign_')):
        pad = 2.05
    elif name.startswith('construction_'):
        ratio,pad = 1.23,1.50
    elif name.startswith('impact_cushion_'):
        ratio,pad = 2.38,2.8
    elif name.startswith('impact_barrel_'):
        ratio,pad = 1.74,1.74
    elif name.startswith(('bench_','rack_')):
        ratio,pad = 1.65,1.84
    elif name.startswith(('bin_','head_','sandbag_')):
        ratio,pad = 1.22,2.1
    elif name in ('cone_004','cone_005'):
        ratio,pad = 1.36,1.73
    elif name.startswith('cone_') and height<.60:
        # Include the former 28 inch silhouette in the comparison.
        center[2] += (.72-height)*.5
        height = .72
    xyz = center+np.array([[0,0,0],[0,0,height*.5],[0,0,-height*.5]])
    uv,d = project(xyz,np.asarray(v['pose']),v['cam'],view_camera(v))
    if min(d)<0 or not ((uv[0]>=0).all() and (uv[0]<[1920,1200]).all()):
        raise ValueError(f'{name} outside {stem(v)}')
    h = int(np.clip(np.linalg.norm(uv[1]-uv[2])*pad,42,min(1200,1920/ratio)))
    w = round(h*ratio)
    x,y = np.rint(np.clip(uv[0]-[w/2,h/2],0,[1920-w,1200-h])).astype(int)
    return int(x),int(y),w,h


def save(path,image):
    if not cv2.imwrite(str(path),image,[cv2.IMWRITE_JPEG_QUALITY,96]):
        raise OSError(path)


def contact(out,entries,tags):
    rows = []
    for name,items,*_ in entries:
        title,prefix,_ = items[0]
        cells = []
        for tag in tags:
            im = cv2.imread(str(out/(prefix+tag+'.jpg')))
            h,w = im.shape[:2]
            scale = min(178/h,222/w)
            cell = np.full((183,232,3),28,np.uint8)
            im = cv2.resize(im,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)
            y,x = (183-len(im))//2,(232-im.shape[1])//2
            cell[y:y+len(im),x:x+im.shape[1]] = im
            cells.append(cell)
        band = np.full((25,696,3),41,np.uint8)
        cv2.putText(band,name+'   '+title.split('  ')[0]+'      Photo   /   '+'   /   '.join(tags[1:]),
                    (8,18),0,.46,(244,244,244),1,cv2.LINE_AA)
        rows.append(np.vstack([band,np.hstack(cells)]))
    if len(rows)%2:
        rows.append(np.zeros_like(rows[0]))
    save(out/'contact.jpg',np.vstack([np.hstack(rows[i:i+2]) for i in range(0,len(rows),2)]))


def compare(targets,out,runs,versions,areas):
    sample = json.loads((runs[1]/'rendered.json').read_text())
    if sample!=json.loads((runs[0]/'rendered.json').read_text()):
        raise ValueError('Camera poses differ')
    parts = defaultdict(list)
    with (out/'objects.csv').open() as file:
        for row in csv.DictReader(file):
            if row['type'] in ('MESH','FONT'):
                parts[row['assembly']].append(row)
    jobs = defaultdict(list)
    items = {name:[None]*len(keys) for name,keys in targets.items()}
    for name,keys in targets.items():
        for index,key in enumerate(keys):
            jobs[key].append((name,index))
    # A camera can be reused after updating a target's crop list.
    missing = set(jobs).difference(stem(v) for v in sample)
    if missing:
        raise ValueError(f'Missing selected cameras: {sorted(missing)}')
    sample = [v for v in sample if stem(v) in jobs]
    (out/'crops').mkdir(exist_ok=True)
    tags = ['drive',*versions]
    with (out/'windows.csv').open('w',newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['assembly','stem','x','y','width','height','index'])
        for v in sample:
            key = stem(v)
            path,mask,_ = view_files(v)
            frames = [cv2.imread(str(path))]
            for run in runs:
                image = cv2.imread(str(run/(key+'.png')))
                frames.append(render_to_photo(image,v['cam'],view_camera(v)))
            for frame in frames:
                frame[mask!=0] = 0
            for name,index in jobs[key]:
                group = parts[name]
                if name in ('cone_004','cone_005'):
                    group = parts['cone_004']+parts['cone_005']
                if name in areas:
                    x,y,w,h = areas[name][key]
                    assert 0<=x<x+w<=1920 and 0<=y<y+h<=1200
                else:
                    x,y,w,h = window(name,group,v)
                prefix = f'crops/{name}_{index}_'
                for tag,frame in zip(tags,frames):
                    save(out/(prefix+tag+'.jpg'),frame[y:y+h,x:x+w])
                title = key.replace('_cam',' · cam')+f'  ·  {w} × {h} px'
                items[name][index] = [title,prefix,name]
                writer.writerow([name,key,x,y,w,h,index])
    entries = [[name,values,None,None,len(values)] for name,values in items.items()]
    template = (ROOT/'scripts/archive/detail_review.html').read_text()
    if (out/'contours').is_dir():
        template = template.replace('<a href="contact.jpg">',
                                    '<a href="contours/index.html">All outlines</a><a href="contact.jpg">')
    (out/'index.html').write_text(template.replace('__DATA__',json.dumps([versions,entries,True])))
    contact(out,entries,tags)
    for run,tag in zip(runs,versions):
        shutil.copyfile(run/'settings.json',out/f'{tag}_settings.json')
    (out/'sample.json').write_text(json.dumps(sample))
    shutil.copyfile(runs[1]/'overview.png',out/'overview.png')
    print(f"{len(sample)} views, {sum(map(len,items.values()))} crop comparisons")


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--targets',type=Path,default=ROOT/'layout/review/component_views.json')
    parser.add_argument('--areas',type=Path,help='Optional fixed windows for long runs and road features')
    parser.add_argument('--sample',type=Path,help='Write the selected views for render.py')
    parser.add_argument('--runs',nargs=2,type=Path,metavar=('BEFORE','AFTER'))
    parser.add_argument('--versions',nargs=2,default=['v14','v15'])
    parser.add_argument('--output',type=Path,help='Folder containing the latest inventory')
    args = parser.parse_args()
    targets = json.loads(args.targets.read_text())
    areas = json.loads(args.areas.read_text()) if args.areas else {}
    targets.update({name:list(windows) for name,windows in areas.items()})
    if args.sample:
        select(targets,args.sample)
    if args.runs and args.output:
        compare(targets,args.output,args.runs,args.versions,areas)
    elif not args.sample:
        parser.error('Provide --sample or both --runs and --output')

