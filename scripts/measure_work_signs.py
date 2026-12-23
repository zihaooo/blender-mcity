"""Multi-view corner measurements of temporary sign panels, in MAP metres.

Measure the top and lateral corners of each orange panel on the original
camera grid. The lower corner often overlaps a sandbag, cone or stand.
The fitted reference point is 43 mm behind the face centre, as in site.json.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

from mcity import ROOT, WORK
from mcity.camera import project
from mcity.ground import surface
from mcity.observe import candidates, index, photo


def corners(params,grade):
    x,y,h,bearing,radius,roll,pitch = params
    a = np.deg2rad(bearing)
    r,t = np.deg2rad([roll,pitch])
    normal = np.array([np.sin(a),np.cos(a),0])
    lateral = np.array([-np.cos(a),np.sin(a),0])
    up = np.array([0,0,1])
    u = np.cos(r)*lateral+np.sin(r)*up
    v = np.cos(t)*(np.cos(r)*up-np.sin(r)*lateral)+np.sin(t)*normal
    center = np.array([x,y,h+grade])+.043*normal
    return center+radius*np.stack([v,u,-v,-u])


def detect(frame,uv,pred):
    radius = int(np.ptp(pred[:,1])*.86)
    if radius<23:
        return
    a,b = np.maximum([0,0],np.rint(uv-radius).astype(int))
    hsv = cv2.cvtColor(frame[b:b+2*radius,a:a+2*radius],cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv,(0,151,94),(13,255,255)) | cv2.inRange(hsv,(170,149,90),(179,255,255))
    blobs = cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),'u1'))
    contours,_ = cv2.findContours(blobs,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return
    contour = cv2.convexHull(max(contours,key=cv2.contourArea))
    outline = cv2.approxPolyDP(contour,radius*.044,True)[:,0]+[a,b]
    if len(outline)<4:
        return
    matched = np.linalg.norm(pred[:,None]-outline,axis=2).argmin(1)[[0,1,3]]
    pts = outline[matched]
    if len(set(matched))==3 and np.linalg.norm(pts-pred[[0,1,3]])<=radius*.44:
        return pts,radius


def measure(row,z):
    x,y,bearing,kind,h,side,roll,pitch = row
    grade = z(np.array([x,y]))
    views,poses,cams = index()
    center = np.array([x,y,h+grade])
    initial = np.array([x,y,h,bearing,side/np.sqrt(2),roll,pitch])

    def predict(p,i):
        return project(corners(p,grade),poses[i],cams[i])[0]

    obs = []
    for i,uv,d,angle in list(candidates(center,bearing,50,2))[:18]:
        if np.cos(np.deg2rad(bearing-angle))<.53:
            continue
        found = detect(photo(i),uv,predict(initial,i))
        if found is not None:
            obs.append((i,*found))
    if len(obs)<3:
        raise ValueError(f'Too few corner observations for {row}')

    def residual(p):
        prior = (p-initial)/[.09,.09,.10,15,.06,7,8]
        errors = [((predict(p,i)[[0,1,3]]-a)*100/r).ravel() for i,a,r in obs]
        return np.hstack([*errors,prior])

    fit = least_squares(residual,initial,loss='soft_l1',f_scale=1.5).x
    for i,pts,r in obs:
        diff = np.linalg.norm(predict(initial,i)[[0,1,3]]-pts,axis=1)
        yield dict(variant=kind,stand_x=x,stand_y=y,g=views[i]['g'],cam=views[i]['cam'],
                   top_px=round(diff[0],2),right_px=round(diff[1],2),left_px=round(diff[2],2),
                   fit_x=round(fit[0],3),fit_y=round(fit[1],3),fit_h=round(fit[2],3),
                   fit_bearing=round(fit[3]%360,1),fit_side=round(fit[4]*np.sqrt(2),3),
                   fit_roll=round(fit[5],1),fit_pitch=round(fit[6],1))


def main(out):
    site = json.loads((ROOT/'layout/placements/site.json').read_text())
    z = surface()
    data = [d for row in site['work_signs'] if row[3]!='stand' for d in measure(row,z)]
    out.parent.mkdir(exist_ok=True,parents=True)
    with out.open('w') as file:
        writer = csv.DictWriter(file,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    error = [row[k] for row in data for k in ('top_px','right_px','left_px')]
    print(len(data),'sign views, median and P90 corner distance (px)',np.percentile(error,[50,90]))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=WORK/'roadside/work_signs.csv')
    main(parser.parse_args().output)
