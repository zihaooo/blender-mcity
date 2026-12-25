"""Fit signal poses to image edges in multiple calibrated training views. Its first estimates, components/traffic_lights/heads_map_xyz.csv,
are in git up to commit b9f091b."""
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import cv2
import numpy as np
from scipy.spatial import cKDTree
from mcity import ROOT, WORK
from mcity.observe import choose, index, photo, project, patch

OUT = ROOT/'eval/stage1/survey'
cv2.setNumThreads(1)
# Visual identifications from multi-view contact sheets. The ramp meters
# and triangular clusters use different visor arrangements from a stack.
TYPES = {'pedestrian':[2,3,57,60,61], 'five':[4,11,15,49], 'four':[24,34,44,55],
         'cluster':[37,47,52,54], 'pair':[46,66,67,68],
         'plate':[7,8,9,12,13,16,19,22,25,31,39,40,41,42,53,64]}
BEARINGS = {1:229,2:280,3:358,45:322,46:207,51:322,59:300,60:278,63:120,67:207}

def landmarks(kind):
    # Front rim, side rails and corners. Weighting is per view and
    # allows partial occlusion behind neighbouring heads and poles.
    if kind=='cluster':
        lamps=[(-.212,.18),(.212,.18),(0,-.18)]
    elif kind=='five':
        lamps=[(0,.356)]+[(y,z) for y in (-.2,.2) for z in (0,-.356)]
    else:
        n={'pedestrian':0,'four':4,'pair':2}.get(kind,3)
        lamps=[(0,.3556*(j-(n-1)/2)) for j in range(n)]
    w,h={'plate':(.308,.664),'pedestrian':(.235,.23),'five':(.51,.664),
         'pair':(.18,.36),'four':(.18,.71),'cluster':(.39,.36)}.get(kind,(.18,.54))
    rim=[]
    for side in (-1,1):
        for val in np.linspace(-.95,.95,10):
            rim.extend([(0,side*w,h*val),(0,w*val,side*h)])
        if kind not in ('plate','five'):
            for val in np.linspace(-.92,.92,7):
                rim.append((-.168,w*side,h*val))
    for y,z in lamps:
        for a in np.linspace(0,2*np.pi,12,endpoint=False):
            rim.append((.02,y+.145*np.cos(a),z+.145*np.sin(a)))
            if np.sin(a)>.2:
                rim.append((.255,y+.145*np.cos(a),z+.145*np.sin(a)))
    return np.asarray(rim)

def prepare(rows):
    jobs={}
    for i,row in enumerate(rows):
        loc=[float(row['map_'+c]) for c in 'xyz']
        bearing=BEARINGS[i] if i in BEARINGS else float(row['facing_deg'])
        kind=next((k for k,items in TYPES.items() if i in items),'stack')
        rows[i]=dict(id=i,kind=kind,seed=np.array([*loc,bearing]),patches=[])
        for v,uv,d,angle in choose(loc,bearing,10,1.6,80):
            jobs.setdefault(v,[]).append((i,uv,d,angle))
    def load(v):
        im=photo(v)
        for i,uv,d,angle in jobs[v]:
            view=index()[0][v]
            origin=rows[i]['seed'][:3]
            # Local pixel Jacobian including the native barrel distortion.
            xyz=origin+np.eye(3)*.001
            p=project(xyz,np.array(view['pose']),view['cam'])[0]
            jac=(p-uv)*1000
            w=max(60,int(2.5*1186/d))
            crop=patch(im,uv,w,w)
            g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
            edges=cv2.Canny(cv2.GaussianBlur(g,(3,3),.7),35,95)
            cost=cv2.distanceTransform(255-edges,cv2.DIST_L2,5)
            rows[i]['patches'].append((v,uv-np.rint(uv)+w//2,jac,cost,d,crop))
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(load,sorted(jobs)))

def fit(item):
    seed=item['seed']
    patches=sorted(item['patches'])
    assert patches
    model=landmarks(item['kind'])
    start=seed.copy()
    if item['id']==50:
        start[:]=[89.27,160.08,10.21,272.52]
    def costs(params):
        yaw=np.radians(90-params[:,3,None])
        c,s=np.cos(yaw),np.sin(yaw)
        x,y,z=model.T
        p=np.stack([x*c-y*s,x*s+y*c,np.broadcast_to(z,(len(c),len(z)))],axis=-1)
        p+=params[:,None,:3]-seed[:3]
        scores=[]
        for v,off,jac,cost,d,_ in patches:
            uv=(p@jac+off).astype('f')
            dist=cv2.remap(cost,uv,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            scores.append(np.mean(1-np.exp(-dist/(.85+55/d)),axis=1))
        return np.mean(scores,axis=0)
    vals=start[None]
    rng=np.random.default_rng(item['id'])
    for width in [.105,.065,.04,.025,.014,.009,.005]:
        delta=rng.normal(size=(196,4))*[width,width,width*.75,width*115]
        cand=np.vstack([vals,vals[np.arange(len(delta))%len(vals)]+delta])
        diff=cand-start
        prior=(diff/[.22,.22,.17,22])**2
        score=costs(cand)+.012*prior.sum(axis=1)
        score[abs(diff).max(axis=1)>28]=10
        vals=cand[np.argsort(score)[:8]]
    pose=vals[0]
    if item['id']==50:
        pose=start
    initial,final=costs(np.array([seed,pose]))
    tiles=[]
    for v,off,jac,cost,d,im in sorted(patches,key=lambda p:p[4])[:4]:
        a=np.radians(90-pose[3])
        c,s=np.cos(a),np.sin(a)
        uv=off+(model@np.array([[c,s,0],[-s,c,0],[0,0,1]])+pose[:3]-seed[:3])@jac
        tile=cv2.resize(im,(136,136))
        for xy in uv:
            cv2.circle(tile,tuple(np.rint((xy+.5)*136/len(im)).astype(int)),1,(45,255,100),-1)
        tiles.append(tile)
    preview=np.hstack(tiles+[np.zeros((136,136,3),'u1')]*(4-len(tiles)))
    cv2.putText(preview,str(item['id']),(3,17),0,.52,(0,0,255),2)
    return dict(id=item['id'],kind=item['kind'],xyz=pose[:3].round(4).tolist(),
                facing_deg=round(float(pose[3]%360),2),views=len(patches),
                prior_loss=round(float(initial),4),edge_loss=round(float(final),4)),preview

def main():
    with (ROOT/'components/traffic_lights/heads_map_xyz.csv').open() as f:
        rows=list(csv.DictReader(f))
    prepare(rows)
    with ThreadPoolExecutor(6) as pool:
        results=list(pool.map(fit,rows))
    poses,tiles=zip(*results)
    out=ROOT/'layout/placements'
    out.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    (out/'traffic_light_heads.json').write_text(json.dumps(poses,indent=2)+'\n')
    for i in range(0,len(tiles),12):
        cv2.imwrite(str(OUT/f'heads_{i:02}.jpg'),np.vstack(tiles[i:i+12]))
    print('Median edge loss before and after', np.median([[p['prior_loss'],p['edge_loss']] for p in poses],axis=0))

if __name__=='__main__':
    main()
