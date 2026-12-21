"""Keep only low-detail crown volumes supported by the overhead reference."""
import json
import numpy as np
from scipy.spatial import cKDTree
from mcity import ROOT, WORK

plan = json.loads((ROOT/'layout/placements/vegetation.json').read_text())
data = np.load(WORK/'ref_objects.npz')
r,g,b = data['rgb'].astype('f').T
h = data['h']
mask = (h>2.4)&(g>r*1.08)&(g>b*1.07)
tree = cKDTree(data['xyz'][mask,:2])
heights = h[mask]
bands = []
for points in plan['bands']:
    strip = []
    for a,b in zip(points,points[1:]):
        length = np.linalg.norm(np.subtract(a,b))
        for xy in np.linspace(a,b,round(length/5.2),endpoint=False):
            obs = tree.query_ball_point(xy,4.5)
            if len(obs)>=18:
                height = np.percentile(heights[obs],93)
                strip.append([*xy.tolist(),round(float(np.clip(height,3,15)),2),len(obs)])
    if strip:
        bands.append(strip)
trees = [p for p in plan['trees'] if len(tree.query_ball_point(p[:2],2.1))>=5]
(WORK/'foliage.json').write_text(json.dumps(dict(trees=trees,bands=bands)))
print(len(trees),'interior trees and',len(bands),'perimeter bands with',sum(map(len,bands)),'crowns')
