"""Compare objects at identical pixel coordinates in training photos and OptiX renders."""
import argparse
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from mcity import ROOT
from mcity.camera import pinhole, render_to_photo
from mcity.ground import surface
from mcity.observe import candidates, index, patch, photo


def targets(site):
    # Keep the review order stable and place the extra survey findings after it.
    for i in [32,35]:
        x,y,_ = site['street_lamps'][i]
        yield 'Lamp',x,y,4.7,None,11
        if i==32:
            yield 'Crossing',67.95,66.62,2.86,46,6
    yield 'Swing gates',106,164,1.03,36,7
    for x,y,az,h,kind in site['utility_poles'][:2]:
        yield kind,x,y,h*.52,az if kind=='antenna' else None,10
    for x,y,az,kind,*_ in site['work_signs'][:8]:
        yield kind,x,y,.91,az,3.3
    for i in range(6):
        x,y,az,h,kind = site['posted_signs'][i]
        yield kind,x,y,h,az,2.4
        if i in (0,1):
            x,y,az,h,name = site['street_names'][i]
            yield name,x,y,h,az,1.85
    for x,y,az,h in site['blue_cabinets'][:2]:
        yield 'Cabinet',x,y,1.17,az,3.6
    yield 'Hydrant',87.22,96.89,.42,None,1.4
    yield 'Reverse',132.39,174.56,2.36,283,2.4
    yield 'Shift',179.73,336.17,.9,155,3.3
    yield 'Cabinet',39.71,153.39,1.2,0,3.6
    yield 'Hydrant',-34.21,169.28,.45,None,1.6
    yield 'Crossing',79.36,54.46,2.85,225,6
    for x,y,az,h,kind in site['posted_signs'][6:52]:
        yield kind,x,y,h,az,2.6
    for x,y,az,h,name,*_ in site['street_names'][2:]:
        yield name,x,y,h,az,2
    for i in (33,34,36,37,38,39):
        x,y,_ = site['street_lamps'][i]
        yield 'Lamp',x,y,4.65,None,11
    yield 'Guy wires',93,115,1.2,263,9.5
    yield 'Guy wires',93,115,1.2,326,10
    yield 'Camera mast',123.26,347.69,4.55,270,10.8
    yield 'Covered unit',22.96,225.89,.62,345,2.5
    yield 'Snow maker',10.42,180.05,1.58,110,4.2
    yield 'Impact barrels',126.72,282.3,.65,214,6
    yield 'Mast blade',89.35,149.24,4.06,273,3.35
    yield 'Ballast bags',109.31,40.78,.93,55,3.1
    for x,y,az,h,kind in site['posted_signs'][52:]:
        yield kind,x,y,h,az,2.5
    yield 'Liberty reverse',86.46,79.61,2.22,15,2
    yield 'Main St',86.81,124.95,2.22,192,2.5


def model_targets(site):
    """Supplement the earlier placement review with close assembly details."""
    for key, row, z, span in [
            ('drums',0,.53,1.9),('drums',1,.53,2),('cones',0,.37,1.4),
            ('cones',1,.37,1.4),('cabinets',0,.9,3),('cabinets',1,.9,3),
            ('globes',1,2.7,3.4),('planters',0,.64,2.2),('yield_posts',0,.65,2),
            ('hydrants',0,.58,1.7),('hydrants',1,.58,1.7),('stones',2,.4,3),
            ('street_lamps',32,8.9,3.2),('street_lamps',8,9,3.6),
            ('street_lamps',35,.88,3.3),('crossing_signals',0,3.1,4.3),
            ('crossing_signals',1,3.1,4.3),('crash_barrels',0,.48,2.4)]:
        xy=site[key][row][:2]
        yield key,*xy,z,None,span
    yield 'W beam',-31.3,16,.51,None,2.3
    yield 'W beam',87.21,145,.54,None,2.8
    yield 'Jersey barrier',127.1,251,.51,None,3.3
    yield 'Rail tracks',-18.7,133,.01,None,5
    yield 'Bus shelter',*site['bus_stop'],1.46,None,5.8
    yield 'Pavilion',*site['pavilion'][:2],2,None,9
    yield 'Tunnel',*site['tunnel'][0],2.55,185,10
    yield 'Cantilever',112.23,197.28,6,0,6
    yield 'South gantry',117,58.85,6.6,180,8
    yield 'North gantry',119,270.7,7,180,9
    yield 'Historic facade',51,112.5,3,180,10
    yield 'West facade',10.8,130,1.65,90,7
    yield 'East facade',33,133,1.65,270,7
    yield 'Test structure',49,212,4,None,13
    yield 'Fence',-39,45,1.3,90,6
    yield 'Tree',*json.loads((ROOT/'layout/placements/vegetation.json').read_text())['inside'][0][2:4],2.5,None,8
    z=surface()
    heads=json.loads((ROOT/'layout/placements/traffic_light_heads.json').read_text())
    for variant in ('pedestrian','cluster','four','pair','five','plate','stack'):
        head=next((r for r in heads if r['kind']==variant),None)
        if head:
            x,y,h=head['xyz']
            yield variant+' signal',x,y,h-z(np.array([x,y])),head['facing_deg'],2.9


    yield 'I-96 and Exit 12',116.7,61.43,7.7,0,8
    yield 'North gantry rear',119,273.3,6.7,0,10


    yield 'Bridge grid',92,161,.01,None,7
    yield 'Tactile paving',75.14,205.97,.142,None,3
    yield 'Tactile paving',30.3,112.28,.142,None,3


def select(sample,models=False):
    site=json.loads((ROOT/'layout/placements/site.json').read_text())
    z=surface()
    views=index()[0]
    chosen={}
    for j,(name,x,y,h,bearing,span) in enumerate([*targets(site),*(model_targets(site) if models else [])],1):
        xyz = np.array([x,y,z(np.array([x,y]))+h])
        possible = candidates(xyz,bearing,100,span*.79)
        fixed = {90:(4722,2),91:(3294,5),99:(1437,3),100:(5481,2),101:(3249,5)}
        fixed.update({144:(409,5),145:(545,5),146:(4792,0),147:(3454,3),148:(4605,1)})
        if j in fixed:
            possible = candidates(xyz,bearing,100,1.8)
            i,uv,d,b = next(a for a in possible if (views[a[0]]['g'],views[a[0]]['cam'])==fixed[j])
        else:
            i,uv,d,b = next(possible)
        v = views[i]
        entry = chosen.setdefault(i,dict(**v,pinhole=pinhole(v['cam']),crops=[]))
        entry['crops'].append(dict(number=j,label=name,xy=[x,y],uv=uv.tolist(),
                                   pixels=min(1120,round(span*1180/d)),bearing=round(b)))
    sample.parent.mkdir(exist_ok=True,parents=True)
    sample.write_text(json.dumps(list(chosen.values()),indent=1)+'\n')
    print(j,'objects and sides in',len(chosen),'views')


def compare(folder):
    views=json.loads((folder/'rendered.json').read_text())
    ids={(v['g'],v['cam']):i for i,v in enumerate(index()[0])}
    results=[]
    def read(view):
        g,c=view['g'],view['cam']
        p=photo(ids[g,c])
        img=render_to_photo(cv2.imread(str(folder/f'g{g:05}_cam{c}.png')),c)
        img[(p==0).all(axis=2)]=0
        for item in view['crops']:
            size=item['pixels']
            def crop(a):
                return cv2.resize(patch(a,item['uv'],size*4//3,size),(316,237),
                                  interpolation=cv2.INTER_AREA if size>237 else cv2.INTER_LINEAR)
            a,b=crop(p),crop(img)
            tile=np.hstack((a,b,cv2.addWeighted(a,.52,b,.48,0)))
            x,y=item['xy']
            n=item['number']
            title=f"{n:02d}   {item['label'].replace('_',' ')}     ({x:.2f}, {y:.2f}) m      g{g:05} cam{c}    {size} px"
            head=np.full((31,tile.shape[1],3),(43,36,26),'u1')
            cv2.putText(head,title,(10,21),0,.55,(242,243,245),1,cv2.LINE_AA)
            results.append((n,np.vstack([head,tile])))
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(read,views))
    results.sort()
    start=0
    for stop in [6,14,22,25,*range(30,len(results),8),len(results)]:
        head=np.full((37,948,3),(28,24,16),'u1')
        for j,name in enumerate(['DRIVE PHOTO','STAGE 1   /   OPTIX','OVERLAY']):
            cv2.putText(head,name,(10+j*316,25),0,.58,(125,212,250),1,cv2.LINE_AA)
        page=np.vstack([head]+[a for _,a in results[start:stop]])
        cv2.imwrite(str(folder/f'objects_{start+1:02}_{stop:02}.jpg'),page,[cv2.IMWRITE_JPEG_QUALITY,94])
        start=stop
    print('Compared',len(results),'crops across',len(views),'views')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--select',type=Path)
    group.add_argument('--compare',type=Path)
    parser.add_argument('--models',action='store_true')
    args=parser.parse_args()
    if args.select:
        select(args.select,args.models)
    else:
        compare(args.compare)
