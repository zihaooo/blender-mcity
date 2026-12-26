"""Calibrated photo survey in MAP coordinates, for measurements only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import cv2
import numpy as np
from scipy.ndimage import map_coordinates
from mcity import BACKBONE, FITTED, WORK
from mcity.camera import project
from mcity.ground import surface

parser=argparse.ArgumentParser()
parser.add_argument('--output')
parser.add_argument('--resolution',type=int,default=25,help='pixels per metre')
parser.add_argument('--n24', action='store_true', help='Use November R3 imagery in July MAP')
opts=parser.parse_args()
if not opts.output:
    opts.output = WORK/('n24_survey.png' if opts.n24 else 'survey.png')
if opts.n24:
    from mcity import n24
    g, poses = n24.poses(False)
    extra = ((g >= 6500) & (g <= 6990) | (g >= 9150) & (g <= 9280) |
             (g >= 10550) & (g <= 10660) | (g >= 10915) & (g <= 11030) |
             (g >= 13290) & (g <= 13375)) & (g % 10 != 0) & (g % 3 == 0)
    choose = np.union1d(g[extra], n24.poses()[0])
    views = [dict(g=k, cam=c, pose=poses[k] @ n24.cam0_from_camera(c)) for k in choose for c in n24.CAMS]
else:
    views=json.loads((FITTED/'survey_views.json').read_text())
cv2.setNumThreads(1)
x=np.arange(-45,202,1/opts.resolution)
y=np.arange(-43,373,1/opts.resolution)
X,Y=np.meshgrid(np.arange(-45,202),np.arange(-43,373))
Z=surface()(np.stack((X,Y),axis=2)).astype('f')


def measure(v):
    pose=np.array(v['pose'])
    u,w=pose[:2,3]
    ix=np.flatnonzero(abs(x-u)<18)
    iy=np.flatnonzero(abs(y-w)<18)
    xx,yy=np.meshgrid(x[ix],y[iy])
    r=(xx-u)**2+(yy-w)**2
    d=(xx-u)*pose[0,2]+(yy-w)*pose[1,2]
    use=(d>2)&(d*d>r*.38)&(r<18**2)
    q,s=xx[use],yy[use]
    h=map_coordinates(Z,[s+43,q+45],order=1)
    if opts.n24:
        uv,dist=project(np.c_[q,s,h],pose,v['cam'],n24.calibration)
        path=n24.photo(v['g'],v['cam'])
    else:
        uv,dist=project(np.c_[q,s,h],pose,v['cam'])
        path=BACKBONE/f"images/cam{v['cam']}/{v['g']:05}.png"
    im=cv2.imread(str(path))
    i,j=np.rint(uv).astype(int).T
    ok=np.flatnonzero((i>=3)&(i<1917)&(j>=5)&(j<1196))
    if v['cam'] in (0,5):
        mask=n24.hood(v["cam"]) if opts.n24 else cv2.imread(str(path.resolve().parents[1]/f"ego_masks/{v['cam']}.png"),0)
        ok=ok[mask[j[ok],i[ok]]==0]
    weight=(6/np.sqrt(r[use][ok]))**3
    iy0,ix0=np.nonzero(use)
    return iy[iy0[ok]],ix[ix0[ok]],weight,im[j[ok],i[ok]]


total=np.zeros((len(y),len(x),3),'f')
n=np.zeros((len(y),len(x)),'f')
with ThreadPoolExecutor(14) as pool:
    for start in range(0,len(views),100):
        for j,i,w,b in pool.map(measure,views[start:start+100]):
            total[j,i]+=b*w[:,None]
            n[j,i]+=w
        if start%500==0:
            print(start,flush=True)
assert cv2.imwrite(str(opts.output),np.clip(total/np.maximum(n[:,:,None],.001),0,255)[::-1].astype('uint8'))
