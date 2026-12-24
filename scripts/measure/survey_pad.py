"""Fill the 18 m survey's blind spot on the skid pad using oblique drive photos."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import cv2
import numpy as np

from mcity import ROOT
from mcity.camera import project
from mcity.ground import surface
from object_views import Drive, photo


def fill(survey, keys):
    # Match ortho.py's pixel centres at 25 px/m. The detail planes were
    # checked by varying the local height and comparing image contrast.
    assert survey.shape[:2] == (10400,6175)
    rig = Drive()
    u,v = np.meshgrid(np.arange(4850,5351),np.arange(1174,1675))
    xy = np.stack((u/25-45,373-(v+1)/25),axis=-1)
    radius = np.linalg.norm(xy-[159.04,316.02],axis=2)
    xyz = np.dstack((xy,surface()(xy)+.02)).reshape(-1,3)

    def sample(key):
        view = rig.view(tuple(key))
        uv,depth = project(xyz,np.asarray(view['pose']),view['cam'])
        uv[depth<1] = -1
        tile = cv2.remap(photo(view),uv.astype('f').reshape(*u.shape,2),None,cv2.INTER_LINEAR)
        valid = tile.max(axis=2)>10
        # Equalise exposure between cameras using the same patch of asphalt.
        level = np.median(tile[valid & (radius<6)],axis=0)
        pos = np.asarray(view['pose'])[:2,3] - [159.04,316.02]
        return tile.astype('f')*(148/level).astype('f'), valid, pos/np.linalg.norm(pos)

    total = np.zeros((*u.shape,3),'f')
    votes = np.zeros(u.shape,'f')
    fx,fy = np.meshgrid(np.fft.fftfreq(u.shape[1],.04),np.fft.fftfreq(u.shape[0],.04))
    signal = np.zeros(u.shape,'complex128')
    weights = np.zeros(u.shape)
    window = np.clip(9-radius,0,1)
    with ThreadPoolExecutor(6) as pool:
        for tile,valid,(dx,dy) in pool.map(sample,keys):
            total[valid] += tile[valid]
            votes += valid
            # A low camera resolves transverse detail much better than
            # detail along the line of sight. For each spatial frequency
            # favour views which see it across the sensor.
            weight = np.exp(-((dx*fx-dy*fy)**2)/3)
            gray = cv2.cvtColor(tile,cv2.COLOR_BGR2GRAY)
            gray[~valid] = 148
            signal += weight*np.fft.fft2((gray-148)*window)
            weights += weight
    assert votes[radius<9].min() >= 8
    detail = total/np.maximum(1,votes[:,:,None])
    gray = cv2.cvtColor(detail,cv2.COLOR_BGR2GRAY)
    focused = 148+np.fft.ifft2(signal/(weights+.08)).real
    detail += (np.clip(8-radius,0,1)*(focused-gray))[:,:,None]
    # Taper the join outside the innermost ring. No stencil or model
    # outline enters the photograph or the survey contrast measurement.
    old = survey[v,u]
    blend = np.clip((9-radius)/2,0,1)
    blend[old.max(axis=2)==0] = 1
    survey[v,u] = np.clip(old+(detail-old)*blend[:,:,None],0,255).astype('uint8')
    print(len(keys),'views, minimum votes near target',int(votes[radius<6].min()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--survey',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args = p.parse_args()
    cv2.setNumThreads(1)
    image = cv2.imread(str(args.survey))
    fill(image,json.loads((ROOT/'layout/review/infill_views.json').read_text())['1'])
    assert cv2.imwrite(str(args.output),image)
