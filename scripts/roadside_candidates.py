"""Triangulate colour observations and cross-check them with compact SfM clusters.

Run after survey.py, mesh.py and roadside_survey.py. These are proposals for
manual review. Output is kept separate from the approved MAP measurements.
"""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import shapely

from mcity import WORK
from mcity.layout import surfaces

# Min/max height of centre, apparent height range (m), minimum aspect ratio.
SEARCH = [
    ('orange_red',(0,4),.22,3.,.08,2.,.24),
    ('yellow',(1,2),1.7,3.6,.28,1.7,.35),
    ('blue',(3,),.6,2.6,.5,2.5,.36),
    ('green',(5,),1.65,3.4,.13,1.,.95),
]


def colour_peaks(features,grid):
    rows,origins,rays = (features[k] for k in ('rows','origin','rays'))
    for label,kinds,hmin,hmax,amin,amax,ratio in SEARCH:
        good = np.isin(rows[:,1],kinds) & (rows[:,4]>=ratio*rows[:,5]) & (rows[:,4]<5*rows[:,5])
        obs,o,r = rows[good],origins[good],rays[good]
        votes = np.zeros_like(grid,dtype='i')
        # Hough votes in XY on the same 25 cm grid as the pole footings.
        for d in np.arange(2.,65.,.26):
            p = o+d*r
            i,j = np.rint((p[:,:2]+[55,48])*4).astype(int).T
            z = p[:,2]-grid[j.clip(0,len(grid)-1),i.clip(0,grid.shape[1]-1)]
            apparent = obs[:,5]*d/1180
            inside = (i>=0)&(i<grid.shape[1])&(j>=0)&(j<grid.shape[0])
            select = inside&(z>=hmin)&(z<=hmax)&(apparent>=amin)&(apparent<=amax)
            np.add.at(votes,(j[select],i[select]),1)
        score = gaussian_filter(votes.astype('f'),.94)
        yy,xx = np.where((score==maximum_filter(score,size=6))&(score>1.8))
        for i,j in zip(xx,yy):
            p = np.array([i/4-55,j/4-48])
            delta = p-o[:,:2]
            t = (delta*r[:,:2]).sum(1)
            z = o[:,2]+t*r[:,2]-grid[j,i]
            size = obs[:,5]*t/1180
            miss = np.abs(delta[:,0]*r[:,1]-delta[:,1]*r[:,0])
            use = (miss<.38)&(t>2)&(t<65)&(z>hmin)&(z<hmax)&(size>amin)&(size<amax)
            if use.sum()<7:
                continue
            mid = np.median(z[use])
            use &= abs(z-mid)<.4
            uv = r[use,:2]
            # Reject near-collinear observations. Roads and long fences can
            # still produce ghost crossings, so never instantiate a vote.
            if len(uv)<7 or np.linalg.svd(uv,compute_uv=False)[1]<.39:
                continue
            yield label,*p,mid,len(uv),len(np.unique(obs[use,0]))


def clusters(data):
    """An independent check for sign backs, dark utility poles and lamps."""
    model = surfaces()
    area = shapely.union_all([model[k] for k in ('segment','highway','intersection') if k in model]).buffer(7)
    xyz,h,rgb = (data[k] for k in ('xyz','h','rgb'))
    for name,lo,hi,radius,min_count,span in [('panel',1.75,3.25,.25,6,1.8),('pole',4.1,10,.34,15,1.9)]:
        sel = (h>=lo)&(h<hi)
        xy,ht,col = xyz[sel,:2],h[sel],rgb[sel].astype(float)
        tree = cKDTree(xy)
        _,labels = connected_components(tree.sparse_distance_matrix(tree,radius,output_type='coo_matrix'))
        for idx in np.split(np.argsort(labels),np.cumsum(np.bincount(labels))[:-1]):
            if len(idx)<min_count:
                continue
            p = xy[idx]
            q = np.median(p,axis=0)
            if np.ptp(p,axis=0).max()>span or not shapely.contains_xy(area,*q):
                continue
            red,green,blue = col[idx].mean(axis=0)
            if len(idx)<14 and green>(red+blue)*.57:
                continue
            yield name,*q,np.median(ht[idx]),len(idx),None


def main(folder):
    with np.load(folder/'features.npz') as f:
        peaks = sorted(colour_peaks(f,np.load(WORK/'foundations.npy')),key=lambda row:-row[4])
    with np.load(WORK/'sfm_objects.npz') as f:
        groups = sorted(clusters(f),key=lambda row:row[2])
    with (folder/'candidates.csv').open('w') as file:
        w = csv.writer(file)
        w.writerow(['source','x_m','y_m','height_m','observations_or_points','views'])
        for label,x,y,h,n,views in peaks+groups:
            w.writerow([label,round(float(x),3),round(float(y),3),round(float(h),3),n,views])
    print(len(peaks),'colour peaks and',len(groups),'compact SfM clusters including existing objects')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--folder',type=Path,default=WORK/'roadside')
    main(parser.parse_args().folder)
