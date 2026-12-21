"""Make a plan of above-ground evidence and index nearby camera views for survey."""
import csv
import json
import cv2
import numpy as np
from mcity import BACKBONE, ROOT, WORK
from mcity.ground import surface
from mcity.camera import project

def collect():
    # The reference is only used for checking. Keep sparse height and
    # colour evidence independent of the SfM survey and generated meshes.
    with (ROOT/'references/E3_wd6copcol/overview.ply').open('rb') as f:
        for line in f:
            if line.startswith(b'element vertex'):
                n = int(line.split()[-1])
            if line.strip() == b'end_header':
                break
        ref = np.fromfile(f, dtype=[('xyz','3f'),('rgb','3u1')], count=n)
    z = surface()
    for name, data in [('ref', ref), ('sfm', np.load(BACKBONE/'sfm_backbone.npz'))]:
        xyz = data['xyz']
        mask = ((xyz > [-69,-73,-6]) & (xyz < [222,398,80])).all(axis=1)
        a = xyz[mask]
        h = a[:,2]-z(a[:,:2])
        keep = h>.24
        np.savez(WORK/(name+'_objects.npz'), xyz=a[keep], h=h[keep], rgb=data['rgb'][mask][keep])
        print(name,keep.sum())
    # Use the fitted rig already cross-checked in cameras.py, with all
    # training backbone poses when surveying details in addition to S-iter.
    frame = np.load(BACKBONE/'sfm_backbone.npz')
    sample = json.loads((WORK/'s_iter.json').read_text())
    rel = {v['cam']:np.linalg.inv(frame['world_from_cam0'][0])@v['pose'] for v in sample[:5]}
    views = [dict(g=int(g),cam=cam,pose=(pose@r).tolist()) for g,pose in zip(frame['g'],frame['world_from_cam0'])
             for cam,r in rel.items()]
    (WORK/'survey_views.json').write_text(json.dumps(views))

def heads():
    with (ROOT/'components/traffic_lights/heads_map_xyz.csv').open() as f:
        return list(csv.DictReader(f))

def plan(bounds, step, scale, name):
    left,bottom,right,top=bounds
    h,w=round((top-bottom)*scale),round((right-left)*scale)
    im=np.full((h,w,3),241,'uint8')
    def pix(xy):
        return np.rint((xy-[left,top])*[scale,-scale]).astype('i')
    import shapely as sh
    from mcity.layout import surfaces
    for k,l in surfaces().items():
        if k in ('segment','sidewalk','island'):
            for line in sh.get_parts(l.boundary):
                cv2.polylines(im,[pix(np.array(line.coords))],False,(180,180,180),1)
    for key in ('ref','sfm'):
        data=np.load(WORK/(key+'_objects.npz'))
        a=data['xyz']
        x,y=pix(a[:,:2]).T
        z=data['h']
        mask=(x>=0)&(y>=0)&(x<w)&(y<h)&(z>.45)
        u,v=x[mask],y[mask]
        rgb=data['rgb'][mask].astype('f')
        colors=np.array([[120,120,120],[200,100,15],[10,30,205],[160,0,150],[30,5,50]])
        col=colors[np.searchsorted([1.4,3,5.5,9],z[mask])]
        col[rgb[:,1]>rgb[:,0]*1.12]=[40,125,50]
        if key=='ref': col=.4*col+135
        im[v,u]=col
    for row in heads():
        x,y=pix(np.array([float(row['map_x']),float(row['map_y'])]))
        cv2.circle(im,(x,y),3,(0,130,240),1)
        if scale>9: cv2.putText(im,row['page_head'],(x+1,y+3),0,.35,(0,65,185),1,cv2.LINE_AA)
    for i in range(left,right,step):
        x=(i-left)*scale
        im[:,x]=im[:,x]*.85
        for j in range(0,h,step*scale*5):
            cv2.putText(im,str(i),(x+2,j+12),0,.4,(120,30,0),1,cv2.LINE_AA)
    for i in range(bottom+step,top,step):
        y=(top-i)*scale
        im[y]=im[y]*.85
        for j in range(0,w,step*scale*5):
            cv2.putText(im,str(i),(j+1,y-2),0,.4,(0,0,140),1,cv2.LINE_AA)
    cv2.imwrite(str(WORK/(name+'.png')),im)

if __name__=='__main__':
    collect()
    plan((-60,-60,210,390),10,4,'objects')
    plan((-40,80,100,210),5,10,'city')
