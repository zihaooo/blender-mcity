"""Find repeatable coloured roadside features across the complete training rig.

Candidates remain measurements. Only placements reviewed against the drive
and overhead height evidence enter the Blender build.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np

from mcity import WORK
from mcity.camera import calibration, _undistort
from mcity.observe import index, photo


def detections(i):
    im = photo(i)
    assert im.shape==(1200,1920,3)
    # Remove exposure-dependent variation while retaining reflective panels.
    hsv = cv2.cvtColor(cv2.resize(im,(960,600),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2HSV)
    masks = [(0,11,128,125),(12,31,117,130),(32,44,115,140),
             (80,115,123,80),(168,179,112,96),(65,96,94,61)]
    found=[]
    for kind,(lo,hi,s,v) in enumerate(masks):
        binary = cv2.inRange(hsv,(lo,s,v),(hi,255,255))
        cleaned = cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((3,3),'u1'))
        contours,_=cv2.findContours(cleaned, cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for a in contours:
            x,y,w,h=cv2.boundingRect(a)
            if w<5 or h<4 or w>325 or h>340 or y+h<115 or x<1 or x+w>=959 or y+h>=599:
                continue
            area=cv2.contourArea(a)
            if area<20 or area<w*h*.16 or not .115<w/h<7:
                continue
            found.append((i,kind,x*2+w-.5,y*2+h-.5,2*w,2*h,round(area/(w*h),3)))
    return found


def survey(root,threads):
    views,poses,cams=index()
    assert len(views)==3075 and all((v['g']+2)%10 for v in views)
    cv2.setNumThreads(1)
    rows=[]
    with ThreadPoolExecutor(threads) as pool:
        for j,batch in enumerate(pool.map(detections,range(len(views))),1):
            rows.extend(batch)
            if j%500==0:
                print(j,'photos',len(rows),'candidates',flush=True)
    data=np.array(rows)
    idx=data[:,0].astype(int)
    rays=np.ones((len(idx),3))
    for c in np.unique(cams):
        sel=cams[idx]==c
        rays[sel,:2]=_undistort(data[sel,2:4].copy(),*calibration(c),None,None,criteria=(3,20,0))[:,0]
    rays=np.einsum('nij,nj->ni',poses[idx,:3,:3],rays)
    rays/=np.linalg.norm(rays,axis=1,keepdims=True)
    np.savez(root/'features.npz',rows=data,origin=poses[idx,:3,3],rays=rays)
    print('Surveyed',len(views),'photos, detections',np.bincount(data[:,1].astype(int)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=WORK/'roadside')
    parser.add_argument('--threads',type=int,default=12)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    survey(args.out,args.threads)
