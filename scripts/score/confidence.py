"""Score a single version from all calibrated views, in 5 m MAP cells."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.tri import Triangulation, LinearTriInterpolator
import numpy as np
import shapely as sh

from mcity import ROOT, WORK, BACKBONE, n24
from mcity.camera import project, view_camera, view_files
from mcity.review import instants, stem

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('run')
parser.add_argument('--site', type=Path, default=WORK/'site.npz')
parser.add_argument('--contours',type=Path,help='Optional assembly_audit.py contour scores')
parser.add_argument('--inventory',type=Path,help='Matching Blender instances.csv')
opts = parser.parse_args()
if bool(opts.contours)!=bool(opts.inventory):
    parser.error('Supply --contours and --inventory together')
out = ROOT/'eval/stage1'/opts.run
views = json.loads((out/'s_iter.json').read_text())
groups = instants(views)
records = json.loads((out/'per_view.json').read_text())
assert [r[4] for r in records] == [stem(v) for v in views]
observations = np.load(out/'observations.npz')
assert sum(r[2] for r in records) == len(observations['d'])

# Use the evaluated version's own grade and boundaries even when comparing
# with an archived surface. Adjacent faces share their boundary vertices.
with np.load(opts.site) as site:
    vertices, faces = site['xyz'], site['tri']
    names = site['names'][site['ids']]
mesh = Triangulation(*vertices[:, :2].T, triangles=faces)
height = LinearTriInterpolator(mesh, vertices[:, 2])


def z(points):
    return height(*points[:, :2].T).filled(np.nan)


def region(take):
    return sh.coverage_union_all(sh.polygons(vertices[faces[take], :2]))


xs = np.arange(-50,201,5)
ys = np.arange(-40,366,5)
x, y = np.meshgrid(xs, ys)
xy = np.c_[x.ravel(), y.ravel()]
xyz = np.c_[xy, z(xy)]
evidence = np.zeros(len(xy))
masks = {}
for v in views:
    pose = np.array(v['pose'])
    offset = xyz - pose[:3, 3]
    depth = offset @ pose[:3, 2]
    distance = np.linalg.norm(offset, axis=1)
    i = np.flatnonzero((depth >= 4) & (distance < 40))
    uv = project(xyz[i], pose, v['cam'], view_camera(v))[0]
    valid = ((uv > 0) & (uv < [1920,1200])).all(axis=1)
    key = (v.get('drive', 'fns'), v['cam'])
    if key not in masks:
        masks[key] = view_files(v)[1]
    u, w = uv[valid].astype(int).T
    valid[valid] = masks[key][w, u] == 0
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
    rendered = np.load(out/'render_road.npz')
    count = histogram(rendered['xy'])
    discrepancy = histogram(rendered['xy'], np.minimum(rendered['d']/30,1))
    errors = .45*errors + .55*(discrepancy+10)/(count+20)
if opts.contours:
    # A compact assembly has a meaningful position in a five-metre cell.
    # Long road runs and cables have distant pivots, so exclude them here.
    with opts.contours.open() as file:
        scores = {row['assembly']:row for row in csv.DictReader(file)}
    assembly_points = []
    with opts.inventory.open() as file:
        for row in csv.DictReader(file):
            result = scores[row['assembly']]
            if not result['within_5px'] or row['collection'].startswith(('road/','terrain')):
                continue
            if max(float(row['max_'+a])-float(row['min_'+a]) for a in 'xy')>5:
                continue
            assembly_points.append([float(row['x']),float(row['y']),1-float(result['within_5px'])])
    if assembly_points:
        data = np.asarray(assembly_points)
        count = histogram(data)
        errors = (errors+histogram(data,data[:,2]))/(1+count)
# Apply the same height gate to both aligned SfM clouds.
support = np.zeros(len(xy))
for source in (BACKBONE, n24.SFM):
    with np.load(source/'sfm_backbone.npz') as sfm:
        points = sfm['xyz']
    if source == n24.SFM:
        points = n24.transform(points, n24.july_from_n24())
    support += histogram(points[np.abs(points[:, 2] - z(points)) < .12])

roads = region(~np.isin(names, ['grass', 'island', 'mulch', 'bare_earth', 'curb', 'curb_drop', 'curb_path']) & ~np.char.startswith(names, 'sidewalk'))
boundaries = [roads.boundary, region(np.char.startswith(names, 'sidewalk')).boundary]
for name in ('gravel', 'pad_concrete', 'island'):
    if np.any(names == name):
        boundaries.append(region(names == name).boundary)
boundary = sh.union_all(boundaries)
near = sh.contains_xy(boundary.buffer(3), *xy.T)
ambiguity = np.where(near, .3+.7*np.exp(-n/100), .25)
risk = .32*np.exp(-evidence/2) + .22*np.exp(-support/10) + .34*errors + .12*ambiguity
road = sh.contains_xy(roads.buffer(2.5), *xy.T)
np.savez(out/'uncertainty.npz', xy=xy, risk=risk, support=support, evidence=evidence)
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
title = 'Stage 1 ground uncertainty' if has_render else 'Projected road uncertainty'
if opts.contours:
    title = 'Ground and assembly uncertainty'
ax.set_title('Mcity    /    '+title, loc='left', pad=12)
fig.colorbar(im,ax=ax,shrink=.62,label='Higher values indicate weaker evidence')
fig.savefig(out/'uncertainty.png', dpi=140)
metrics = dict(views=len(views), instants=len(groups), with_edges=sum(r[2]>0 for r in records),
               weak_cells_xy_m=np.array(worst).tolist())
if has_render:
    metrics['image_comparison'] = json.loads((out/'render_metrics.json').read_text())
if opts.contours:
    metrics['local_assemblies'] = len(assembly_points)


def summary(d):
    return dict(samples=len(d), median_px=float(np.median(d)),
                p90_px=float(np.percentile(d,90)), within_10px=float(np.mean(d<=10)))


for flag, name in [(False,'boundary'),(True,'paint')]:
    metrics[name] = summary(observations['d'][observations['paint']==flag])
(out/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
