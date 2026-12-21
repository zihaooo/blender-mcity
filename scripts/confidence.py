"""Combine camera support, SfM density, tracing and image residuals in 5 m cells."""
import json

import sys

import matplotlib.pyplot as plt
import numpy as np
import shapely as sh

from mcity import ROOT, WORK
from mcity.camera import project
from mcity.ground import surface
from mcity.layout import surfaces, outlines

out = ROOT/'eval/stage1'/sys.argv[1]
views = json.loads((out/'s_iter.json').read_text())
observations = np.load(out/'observations.npz')
model = surfaces()
z = surface()
xs = np.arange(-50,201,5)
ys = np.arange(-40,366,5)
x, y = np.meshgrid(xs, ys)
xy = np.c_[x.ravel(), y.ravel()]
xyz = np.c_[xy, z(xy)]
evidence = np.zeros(len(xy))
for v in views:
    pose = np.array(v['pose'])
    offset = xyz - pose[:3, 3]
    depth = offset @ pose[:3, 2]
    distance = np.linalg.norm(offset, axis=1)
    i = np.flatnonzero((depth >= 4) & (distance < 40))
    uv = project(xyz[i], pose, v['cam'])[0]
    i = i[((uv > 0) & (uv < [1920,1200])).all(axis=1)]
    # Estimate incidence using the fitted local ground normal.
    slope = np.stack([z(xy[i]+step)-z(xy[i]-step) for step in ([.5,0],[0,.5])], axis=1)
    incidence = (np.sum(slope*offset[i,:2],axis=1)-offset[i,2]) / distance[i]
    evidence[i] += np.clip(incidence*6,0,1)/(1+(distance[i]/15)**2)

def histogram(pts, weights=None):
    return np.histogram2d(pts[:,1], pts[:,0], bins=[np.r_[ys-2.5,ys[-1]+2.5],
                           np.r_[xs-2.5,xs[-1]+2.5]], weights=weights)[0].ravel()

n = histogram(observations['xy'])
residual = histogram(observations['xy'], np.minimum(observations['d']/30, 1))
errors = (residual + .5*20)/(n + 20)
has_render = (out/'render_road.npz').exists()
if has_render:
    with np.load(out/'render_road.npz') as rendered:
        count = histogram(rendered['xy'])
        discrepancy = histogram(rendered['xy'], np.minimum(rendered['d']/30,1))
    errors = .45*errors + .55*(discrepancy+10)/(count+20)
support = histogram(np.load(WORK/'ground.npz')['support'])
# Unmeasured areas and unobserved boundaries are uncertain even when
# observation residuals elsewhere are low.
boundary = sh.union_all([area.boundary for area in outlines(model)])
near = sh.contains_xy(boundary.buffer(3), *xy.T)
ambiguity = np.where(near, .3+.7*np.exp(-n/100), .25)
risk = .32*np.exp(-evidence/2) + .22*np.exp(-support/10) + .34*errors + .12*ambiguity
road = sh.contains_xy(model['segment'].buffer(2.5), *xy.T)
worst = []
for i in np.argsort(-risk):
    if not road[i] or any(np.linalg.norm(xy[i]-point) < 30 for point in worst):
        continue
    worst.append(xy[i])
    if len(worst) == 6:
        break
print('Weak coverage or uncertain outline (MAP metres)', np.array(worst))
fig, ax = plt.subplots(figsize=(7,10), layout='constrained')
im = ax.pcolormesh(x, y, risk.reshape(x.shape), cmap='magma_r', vmin=0, vmax=1, shading='nearest')
for line in sh.get_parts(boundary):
    ax.plot(*line.xy, color='white', lw=.65, alpha=.9)
for i, (u,v) in enumerate(worst,1):
    ax.text(u,v,str(i),ha='center',va='center',fontsize=9,
            bbox=dict(boxstyle='circle,pad=.3',fc='white',ec='black'))
ax.set(xlim=(-50,200),ylim=(-40,365),aspect='equal',xlabel='East (m)',ylabel='North (m)')
ax.set_title('Mcity    /    Stage 1 ground uncertainty' if has_render else
             'Mcity    /    Projected road uncertainty', loc='left', pad=12)
fig.colorbar(im,ax=ax,shrink=.62,label='Higher values indicate weaker evidence')
fig.savefig(out/'uncertainty.png', dpi=140)
metrics = dict(views=len(views), with_edges=sum(r[2]>0 for r in json.loads((out/'per_view.json').read_text())),
               weak_cells_xy_m=np.array(worst).tolist())
if has_render:
    metrics['image_comparison'] = json.loads((out/'render_metrics.json').read_text())
if len(views)>615:
    metrics['standard'] = {}
    metrics['supplement'] = {}
    split = sum(r[2] for r in json.loads((out/'per_view.json').read_text())[:615])
def summary(d):
    return dict(samples=len(d), median_px=float(np.median(d)),
                p90_px=float(np.percentile(d,90)), within_10px=float(np.mean(d<=10)))
for flag, name in [(False,'boundary'),(True,'paint')]:
    d = observations['d']
    keep = observations['paint']==flag
    metrics[name] = summary(d[keep])
    if len(views)>615:
        metrics['standard'][name] = summary(d[:split][keep[:split]])
        metrics['supplement'][name] = summary(d[split:][keep[split:]])
(out/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
