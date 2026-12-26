"""Calibrated, hood-masked photo patches for multi-view measurements."""
import json
import numpy as np
import cv2
from functools import lru_cache
from . import BACKBONE, DRIVE, FITTED, WORK
from .camera import project, calibration, CAMS

@lru_cache(None)
def index():
    views = json.loads((FITTED/'survey_views.json').read_text())
    poses = np.array([v['pose'] for v in views])
    cams = np.array([v['cam'] for v in views])
    return views, poses, cams

@lru_cache(32)
def photo(i):
    v = index()[0][i]
    path = BACKBONE / f"images/cam{v['cam']}/{v['g']:05}.png"
    image = cv2.imread(str(path))
    if v['cam'] in (0,5):
        mask = cv2.imread(str(path.resolve().parents[1]/f"ego_masks/{v['cam']}.png"),0)
        image[mask!=0]=0
    return image

def candidates(xyz, bearing=None, reach=70, size=1.5):
    views, poses, cams = index()
    offset = poses[:,:3,3]-xyz
    camera = -np.einsum('ni,nij->nj',offset,poses[:,:3,:3])
    d = camera[:,2]
    angle = np.degrees(np.arctan2(offset[:,0],offset[:,1]))%360
    r=np.linalg.norm(offset,axis=1)
    uv=np.zeros((len(d),2))
    for cam in CAMS:
        sel=(cams==cam)&(d>1)&(r<reach)
        if not sel.any():
            continue
        uv[sel]=cv2.projectPoints(camera[sel],np.zeros(3),np.zeros(3),*calibration(cam))[0][:,0]
    radius=np.minimum(1160*size/np.maximum(d,1)*.5,470)
    margin=np.minimum(uv,[1919,1199]-uv).min(axis=1)
    possible=(d>2)&(r<reach)&(margin>radius*.65)
    score=r+np.maximum(0,radius-margin)*.12
    if bearing is not None:
        score+=25*(1-np.cos(np.radians(angle-bearing)))
    for i in np.argsort(np.where(possible,score,np.inf))[:possible.sum()]:
        yield i, uv[i], d[i], angle[i]

def choose(xyz, bearing=None, count=5, size=1.5, reach=70):
    seen=[]
    for i,uv,d,angle in candidates(xyz,bearing,reach,size):
        if any(abs((angle-a+180)%360-180)<16 and abs(d-t)<.4*d for a,t in seen):
            continue
        seen.append((angle,d))
        yield i,uv,d,angle
        if len(seen)>=count:
            break

def patch(im, uv, width, height):
    x,y=np.rint(uv).astype(int)-[width//2,height//2]
    block=np.zeros((height,width,3),'u1')
    l,b=max(0,x),max(0,y)
    t=im[b:y+height,l:x+width]
    block[b-y:b-y+len(t),l-x:l-x+t.shape[1]]=t
    return block

def sheet(targets, name, count=3, w=300,h=200):
    tasks={}
    sheet=np.zeros((len(targets)*h,count*w,3),'u1')
    for j,(label,xyz,bearing,size) in enumerate(targets):
        for k,(i,uv,d,angle) in enumerate(choose(xyz,bearing,count,size*.65,150)):
            tasks.setdefault(i,[]).append((j,k,label,uv,d,angle,size))
    for i,batch in tasks.items():
        im=photo(i)
        for j,k,label,uv,d,angle,size in batch:
            s=min(1200,int(size*1180/d))
            crop=cv2.resize(patch(im,uv,int(s*w/h),s),(w,h))
            v=index()[0][i]
            txt=f"{label} {v['g']}/{v['cam']} {angle:.0f}"
            cv2.putText(crop,txt,(1,14),0,.43,(0,0,0),3)
            cv2.putText(crop,txt,(1,14),0,.43,(50,255,255),1,cv2.LINE_AA)
            sheet[j*h:j*h+h,k*w:k*w+w]=crop
    cv2.imwrite(str(WORK/(name+'.jpg')),sheet)
