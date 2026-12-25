"""Calibrate the printed arrow on frames disjoint from the comparison crops."""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]/d) for d in ('measure', 'score')]
from pathlib import Path
import argparse
import json
import sys

import numpy as np
import cv2

from crossing_review import SITE, SIZE, SCALE, measure
from object_views import Drive, photo
from mcity import ROOT

from components.traffic_control.sign.warning.graphics import ARROW


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('fit',type=Path)
    p.add_argument('--exclude',type=Path,required=True)
    args = p.parse_args()
    excluded = {(v['g'],v['cam']) for v in json.loads(args.exclude.read_text())}
    drive = Drive()
    votes = []
    for name,pole in zip(('west','east'),SITE['solar_crossings']):
        obs = json.loads((args.fit/(name+'.json')).read_text())['panels']['arrow']['observations']
        for row in obs:
            key = row['g'],row['cam']
            assert key not in excluded
            v = drive.view(key)
            masks = measure(v,[photo(v)],pole,True)
            if not isinstance(masks,str):
                votes.append((name,key,masks[1][0]))
    # Equal weight per pole so a slow pass on one side cannot dominate.
    means = [np.mean([mask for side,key,mask in votes if side==name],axis=0) for name in ('west','east')]
    expected = np.mean(means,axis=0)
    # Soft overlap over the observed ink probability, bounded to engineering
    # adjustments to an existing smooth polygon. No per-pixel mesh tracing.
    best = -1
    for sx in (.975,1.,1.025):
        for sy in (1.,1.025,1.05,1.075):
            shape = (SIZE/2+np.array(ARROW)*[sx,-sy]*SCALE/1000).round().astype('i')
            shape = cv2.fillPoly(np.zeros((SIZE,SIZE),'u1'),[shape],1)
            k = 7
            scores = cv2.matchTemplate(np.pad(expected,k).astype('f'),shape.astype('f'),cv2.TM_CCORR)
            y,x = np.unravel_index(scores.argmax(),scores.shape)
            overlap = scores[y,x]
            score = overlap/(shape.sum()+expected.sum()-overlap)
            if score > best:
                best = score
                result = dict(scale=[sx,sy], offset_mm=np.rint(np.array([x-k,k-y])*1000/SCALE).astype(int).tolist())
    result['frames'] = [key for _,key,_ in votes]
    print(result)
    (args.fit/'arrow_fit.json').write_text(json.dumps(result,indent=1))
    cv2.imwrite(str(args.fit/'arrow_votes.png'),np.round(expected*255).astype('u1'))


if __name__=='__main__':
    main()
