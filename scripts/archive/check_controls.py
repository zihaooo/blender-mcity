"""Review selected photo landmarks against actual tessellated pavement and paint."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from mcity import ROOT, WORK
from mcity.camera import project, CAMS, calibration


def sample_boundary(path, asphalt=False, details=False):
    data=dict(np.load(path))
    tri=data['tri']
    name=data['names'][data['ids']]
    paved=(data['delta']==0)&~np.isin(name,['grass','gravel','island'])
    if asphalt:
        paved &= name!='curb_gutter'
    lines=np.vstack([tri[:,[i,(i+1)%3]] for i in range(3)])
    lines.sort(axis=1)
    order=np.lexsort(lines.T)
    pairs=np.flatnonzero((np.diff(lines[order],axis=0)==0).all(axis=1))
    a=order[pairs]%len(tri)
    b=order[pairs+1]%len(tri)
    edges=data['xyz'][lines[order[pairs]]]
    exterior=paved[a]!=paved[b]
    curb=edges[exterior]
    if details:
        # Include the top outlines of the walk and warning panels in
        # interactive review. Keep the original road-only control metric.
        from mcity.layout import height
        walk=np.char.startswith(name,'sidewalk')
        raised=(walk[a]|walk[b]) & (name[a]!=name[b]) & ~exterior
        idx=lines[order[pairs[raised]]]
        extra=edges[raised]
        extra[:,:,2]+=height(data,np.maximum(data['delta'][a[raised]],data['delta'][b[raised]])[:,None],idx)
        # The November pass goes around the unpaved return and across a
        # flush slab. Include their boundaries on the inspection overlays.
        joint = ((name[a]=='gravel') & (name[b]=='grass') |
                 (name[b]=='gravel') & (name[a]=='grass') |
                 ((name[a]=='pad_concrete') != (name[b]=='pad_concrete')))
        curb=np.concatenate([curb,extra,edges[joint]])
    paint=edges[data['paint_ids'][a]!=data['paint_ids'][b]]+[0,0,.01]
    return curb,paint


def curves(edges,pose,cam,intrinsics=calibration):
    centre=edges.mean(axis=1)
    near=np.linalg.norm(centre-pose[:3,3],axis=1)<40
    front=((edges-pose[:3,3])@pose[:3,2]>1.3).all(axis=1)
    a,b=edges[front&near].transpose(1,0,2)
    # Densify analytically before distortion, so long edges at the image
    # perimeter are not treated as straight in the native camera.
    n=np.maximum(1,np.ceil(np.linalg.norm(b-a,axis=1)/.04).astype(int))
    t=(np.arange(n.sum())-np.repeat(n.cumsum()-n,n))/np.repeat(n,n)
    u=np.repeat(a,n,axis=0)
    step=np.repeat((b-a)/n[:,None],n,axis=0)
    start=u+t[:,None]*np.repeat(b-a,n,axis=0)
    return np.stack([project(start,pose,cam,intrinsics)[0],project(start+step,pose,cam,intrinsics)[0]],axis=1)


def residual(edges,pose,cam,points):
    a,b=curves(edges,pose,cam).transpose(1,0,2)
    d=b-a
    rel=points[:,None]-a[None]
    t=(rel*d).sum(axis=2)/np.maximum(1e-12,(d*d).sum(axis=1))
    offset=rel-np.clip(t,0,1)[:,:,None]*d
    return np.linalg.norm(offset,axis=2).min(axis=1)


def stripe_residual(edges,pose,cam,points):
    """Centre-to-centre horizontal distances at surveyed image rows.

    These continuous white lines meet the image rows transversely. Cross
    both sides of the stroke, excluding long gaps between stripes. Report
    missing correspondences separately rather than matching another lane.
    """
    a,b=curves(edges,pose,cam).transpose(1,0,2)
    errors=[]
    for u,v in points:
        take=(a[:,1]>v)!=(b[:,1]>v)
        p,q=a[take],b[take]
        x=np.sort(p[:,0]+(v-p[:,1])*(q[:,0]-p[:,0])/(q[:,1]-p[:,1]))
        # Match the closest *edge* first, then the second side of the
        # stroke. Junctions of two painted strokes can have a single span.
        widths=np.diff(x)
        centres=(x[1:]+x[:-1])/2
        use=(widths>=1)&(widths<85)&(abs(centres-u)<75)
        if not use.any():
            errors.append(np.nan)
            continue
        # The closest crossing on either side of the pick bounds the stroke.
        spans=(x[:-1]<=u)&(x[1:]>=u)
        possible=use&spans if (use&spans).any() else use
        errors.append(np.min(abs(centres[possible]-u)))
    return np.array(errors)


def evaluate(path,poses):
    boundary,paint=sample_boundary(path)
    asphalt,_=sample_boundary(path,asphalt=True)
    results={}
    for g,cam,feature,uv in json.loads((ROOT/'layout/review/camera_checks.json').read_text())['picks']:
        mark=feature.endswith('_in')
        edges=paint if mark else (asphalt if feature=='east_split' else boundary)
        px=(np.asarray(uv)+.5)*2-.5
        measure=stripe_residual if mark else residual
        errors=measure(edges,poses[g,cam],cam,px)
        results.setdefault((g,cam),[]).extend(errors.tolist())
    return results


def compare_images(folder,keys,baseline,after):
    columns=['Photo','Earlier layout','Revised layout']
    frame=np.full((len(keys)*222+100,1952,3),(34,28,23),np.uint8)
    cv2.putText(frame,'Mcity    /    Road geometry     +     Selected camera checks',
                (16,33),0,.86,(255,255,255),2,cv2.LINE_AA)
    for j,name in enumerate(columns):
        cv2.putText(frame,name,(14+j*648,80),0,.67,(219,205,191),1,cv2.LINE_AA)
    for i,(g,c) in enumerate(keys):
        a=400*CAMS.index(c)
        photos=[cv2.imread(str(run/f'g{g:05}.jpg'))[a:a+400] for run in (baseline,after)]
        crops=[photos[1][:,:640],photos[0][:,640:],photos[1][:,640:]]
        for j,crop in enumerate(crops):
            y,x=94+i*222,8+j*648
            frame[y:y+214,x:x+640]=crop[173:387]
            if not j:
                cv2.rectangle(frame,(x,y),(x+144,y+25),(34,28,23),-1)
                cv2.putText(frame,f'g{g}   cam {c}',(x+5,y+18),0,.55,(255,255,255),1,cv2.LINE_AA)
    cv2.imwrite(str(folder/'before_after.jpg'),frame,[cv2.IMWRITE_JPEG_QUALITY,95])


def stats(errors):
    matched=np.asarray(errors)[np.isfinite(errors)]
    result=dict(samples=len(errors),missing=len(errors)-len(matched))
    if len(matched):
        result.update(median_px=round(float(np.median(matched)),2),
                      p90_px=round(float(np.percentile(matched,90)),2))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--road-run',type=str,required=True)
    parser.add_argument('--before-run',default='layout05')
    parser.add_argument('--before-site',type=Path)
    args=parser.parse_args()
    out=ROOT/'eval/stage1'/args.road_run
    poses={(v['g'],v['cam']):np.asarray(v['pose']) for v in json.loads((out/'s_iter.json').read_text())
           if v.get('drive','fns')=='fns'}
    keys=list(map(tuple,json.loads((ROOT/'layout/review/review.json').read_text())['regression_views']))
    compare_images(out,keys,out.parent/args.before_run,out)
    after=evaluate(WORK/'site.npz',poses)
    before=evaluate(args.before_site,poses) if args.before_site else {}
    records=[]
    for g,c in after:
        item=dict(g=g,cam=c,after=stats(after[g,c]))
        if before:
            item['before']=stats(before[g,c])
        print(g,c,item.get('before'),item['after'])
        records.append(item)
    lines={(g,c) for g,c,feature,_ in json.loads((ROOT/'layout/review/camera_checks.json').read_text())['picks']
           if feature.endswith('_in')}
    result=dict(controls=records)
    for name,group in [('paving',[k for k in keys if k not in lines]),
                       ('stripe',[k for k in keys if k in lines])]:
        result[name]={'after':stats([v for k in group for v in after[k]])}
        if before:
            result[name]['before']=stats([v for k in group for v in before[k]])
        print(name,result[name])
    (out/'controls.json').write_text(json.dumps(result,indent=2)+'\n')
