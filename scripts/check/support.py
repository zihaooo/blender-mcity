"""Check placement evidence against above-ground colour and height observations."""
import json
import argparse
from pathlib import Path
from scipy.spatial import cKDTree
import numpy as np
from mcity import WORK,ROOT

parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,default=WORK/'support.json')
args=parser.parse_args()
p=ROOT/'layout/placements'
site=json.loads((p/'site.json').read_text())
heads=json.loads((p/'traffic_light_heads.json').read_text())
signals=json.loads((p/'signal_supports.json').read_text())
ref=np.load(WORK/'ref_objects.npz')
xyz,h,rgb=ref['xyz'],ref['h'],ref['rgb'].astype('f')
tree=cKDTree(xyz[:,:2])
sfm = np.load(WORK/'sfm_objects.npz')
sparse_tree = cKDTree(sfm['xyz'][:,:2])
sparse_h = sfm['h']
rows=[]


def check(kind,i,points,r,hmin):
    pts=np.array(points)
    hits=tree.query_ball_point(pts,r)
    valid=[]
    for hit in hits:
        idx=np.asarray(hit,dtype=int)
        idx=idx[h[idx]>hmin]
        red,green,blue=rgb[idx].T
        if kind=='drums':
            idx=idx[(red>1.4*green)&(red>100)&(green>1.15*blue)]
        else:
            idx=idx[(green<1.26*red+8)|(blue>green)]
        valid.append(len(idx))
    sparse_hits = sum(np.count_nonzero(sparse_h[ix]>hmin)
                      for ix in sparse_tree.query_ball_point(pts,r))
    rows.append(dict(sfm_hits=int(sparse_hits),kind=kind,index=i,xy=pts[0].tolist(),radius=r,min_h=hmin,
                     hits=sum(valid),fraction=round(np.mean(np.array(valid)>0),3)))
    if not sum(valid) or np.mean(np.array(valid)>0)<.45:
        print(kind,i,pts[0],'ref',sum(valid),'sfm',sparse_hits)


def line(key,i,xy,r,hmin):
    samples=[]
    for a,b in zip(xy,xy[1:]):
        samples.extend(np.linspace(a,b,int(np.linalg.norm(np.subtract(a,b)))+2))
    check(key,i,samples,r,hmin)


for key,r,ht in [('furniture',.55,.28),('street_lamps',.55,.75),('globes',.5,.75),('drums',.51,.25),('posted_signs',.55,1.4),
                 ('pails',.16,.2),('bare_sign_posts',.29,.5),
                 ('street_names',.64,1.65),('work_signs',.74,.28),('blue_cabinets',.88,1.3),
                 ('utility_poles',.5,3),('solar_crossings',.54,2.9),('crash_barrels',.46,.38),('ballast',.4,.24),
                 ('cones',.29,.24),('yield_posts',.34,.47),('hydrants',.34,.38),('planters',.58,.45),('stones',.65,.245),('cabinets',.98,.65),('crossing_signals',.65,2)]:
    for i,row in enumerate(site[key]):
        if key == 'hydrants' and len(row) == 5:
            # Sample the tilted barrel and bonnet as well as the buried socket.
            tilt, az = np.radians(row[3:])
            step = np.sin(tilt)*np.array([np.sin(az), np.cos(az)])
            check(key,i,[row[:2]+step*d for d in (.32,.57)],r,ht)
        else:
            check(key,i,[row[:2]],r,ht)
for key,r,ht in [('gates',.38,.53),('facades',.65,2),('frames',1,5),('guardrails',1,.38),('barriers',1,.4),('crash_cushions',.42,.22)]:
    for i,row in enumerate(site[key]):
        line(key,i,[row['post'][:2],row['free'][:2]] if key == 'gates' else row[:2] if key in ('facades','crash_cushions') else row,r,ht)
for name,run in json.loads((ROOT/'layout/placements/fences.json').read_text()).items():
    if name != 'frame':
        line('fences',name,[p[:2] for p in run['posts']],1.6,1)
for i,xy in enumerate(site['divider']['posts']):
    check('divider_post',i,[xy],.23,.55)
for i,(a,b,y,top) in enumerate(site['gantries']):
    line('gantry',i,[(a,y),(b,y)],1.6,5)
check('gate_post',0,[site['gate_post']],.38,1)
for name, plan in site['service_yard'].items():
    x, y = plan['front'][:2]
    half = plan['width']/2
    line(name,0,[(x,y-half),(x,y+half)],.64,1.5)
line('tunnel',0,site['tunnel'],1.8,3.5)
for key,r,ht in [('blue_cover',.65,.4),('snow_maker',.8,1.6),('bus_stop',2.7,2),('pavilion',3.2,2.6),('water_tower',4,27),('cantilever',1,4)]:
    check(key,0,[site[key][:2]],r,ht)
for k,a in signals['posts'].items():
    check('signal_pole',k,[a],.64,2.4)
for a,ids in signals['mounted']:
    if not isinstance(a,str):
        check('mount',ids[0],[a],.85,.24 if ids[0]==67 else .6)
for i,(key,anchor,*_) in enumerate(site['guy_anchors']):
    check('guy',i,[anchor],.92,.3)
for i,(key,*_) in enumerate(site['mast_blades']):
    check('mast_blade',i,[signals['posts'][key]],1.3,3.6)
for row in heads:
    assert row['views']>=2
args.output.parent.mkdir(exist_ok=True,parents=True)
args.output.write_text(json.dumps(rows,indent=1)+'\n')
print(len(rows),'support checks;',len(heads),'photo fits')
