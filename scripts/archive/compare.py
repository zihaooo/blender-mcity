"""Evaluate calibrated OptiX images on the native S-iter pixel grid."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import csv
import hashlib
import json
import shutil
import cv2
import numpy as np

from mcity import ROOT, WORK
from mcity.camera import view_files, view_camera, project, warp_grid, render_to_photo
from mcity.review import instant, instants, stem


def edge_map(image):
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.Canny(cv2.GaussianBlur(grey,(5,5),1),40,95,L2gradient=True)


def summary(d):
    if not len(d):
        return None
    return dict(count=len(d), median_px=float(np.median(d)), p90_px=float(np.percentile(d,90)),
                within_10px=float(np.mean(d<=10)))


def read(path, mode=cv2.IMREAD_COLOR):
    image = cv2.imread(str(path), mode)
    if image is None:
        raise ValueError(f'Could not load {path}')
    return image


def metric_pixels(render_edges, distance, pose, cam, intrinsics):
    # Use the same triangulated surface boundary samples as photo_check.
    # Score the *rendered* edge closest to the projected sample within 4 px.
    # Unseen or uncontrasted boundaries get no observation here.
    idx = np.asarray(TREE.query_ball_point(pose[:2,3],30),dtype=int)
    idx = idx[(POINTS[idx]-pose[:3,3]) @ pose[:3,2] > 4]
    if not len(idx):
        return np.empty((0,3),'f')
    uv = np.rint(project(POINTS[idx],pose,cam,intrinsics)[0]).astype(int)
    keep = ((uv>=5)&(uv<[1915,1195])).all(axis=1)
    x,y = uv[keep].T
    xy = POINTS[idx[keep],:2]
    dx,dy = np.meshgrid(np.arange(-4,5),np.arange(-4,5))
    offsets = np.c_[dx.ravel(),dy.ravel()]
    r2 = (offsets**2).sum(axis=1)
    order = np.argsort(r2,kind='stable')
    offsets = offsets[order[r2[order]<=16]]
    u,v = x[:,None]+offsets[:,0], y[:,None]+offsets[:,1]
    response = render_edges[v,u]
    sample = np.flatnonzero(response.any(axis=1))
    col = response[sample].argmax(axis=1)
    d = distance[v[sample,col],u[sample,col]]
    return np.c_[xy[sample],d].astype('f')


def tile(image, label):
    img = cv2.resize(image,(640,400),interpolation=cv2.INTER_AREA)
    cv2.rectangle(img,(0,0),(640,27),(37,30,25),-1)
    cv2.putText(img,label,(13,19),cv2.FONT_HERSHEY_SIMPLEX,.54,(252,250,247),1,cv2.LINE_AA)
    return img


def compare(v):
    cam = v['cam']
    path, mask, _ = view_files(v)
    photo = read(path)
    padded = read(OUT/(stem(v)+'.png'))
    assert padded.std()>1 and padded.shape[:2]==tuple(v['pinhole'][1::-1])
    render = render_to_photo(padded,cam,view_camera(v))
    # Use the same road-facing window for every camera. Some input
    # directories have no sky masks. Keep the full frame for visual review.
    valid = mask == 0
    valid[:680] = False
    valid[:4] = valid[-4:] = False
    valid[:,:4] = valid[:,-4:] = False
    real,sim = edge_map(photo),edge_map(render)
    real[~valid] = sim[~valid] = 0
    distance = cv2.distanceTransform(255-real,cv2.DIST_L2,5)
    distances = distance[sim>0]
    assoc = metric_pixels(sim,distance,np.array(v['pose']),cam,view_camera(v))
    photo[mask!=0] = render[mask!=0] = 0
    overlay = cv2.addWeighted(photo,.54,render,.46,0)
    names = {0:'Front',1:'Front left',2:'Front right',3:'Back left',4:'Back right',5:'Back'}
    row = np.hstack([tile(photo,f'{instant(v)}    /    {names[cam]}    /    Photo'),
                     tile(render,'Cycles    /    OptiX'),tile(overlay,'Overlay    /    46% render')])
    return row,distances,assoc


def save_sheet(rows, key):
    path = OUT/'sheets'/(key+'.jpg')
    if not cv2.imwrite(str(path),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,91]):
        raise RuntimeError(str(path))


def main(opts):
    global OUT, TREE, POINTS
    OUT = ROOT/'eval/stage1'/opts.run
    sample = json.loads((OUT/'rendered.json').read_text())
    assert sample==json.loads((OUT/'s_iter.json').read_text())
    groups = instants(sample)
    assert sample == json.loads((WORK/'review.json').read_text())
    road = OUT.parent/opts.road_run
    assert sample==json.loads((road/'s_iter.json').read_text())
    hashes = json.loads((OUT/'settings.json').read_text())['sha256']
    layout_hashes = json.loads((road/'versions.json').read_text())
    site = str(opts.site.resolve().relative_to(ROOT))
    assert layout_hashes[site] == hashlib.sha256(opts.site.read_bytes()).hexdigest()
    for path,digest in hashes.items():
        if path.startswith(('layout/','scene/','src/mcity/','scripts/mesh')):
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
    (OUT/'sheets').mkdir(exist_ok=True)
    cv2.setNumThreads(1)
    for c, camera in {(v['cam'], view_camera(v)) for v in sample}:
        warp_grid(c, camera)
    from photo_check import boundary_samples
    from scipy.spatial import cKDTree
    POINTS, _ = boundary_samples(opts.site)
    TREE = cKDTree(POINTS[:, :2])
    rows,distances,assoc,records = [],[],[],[]
    with ThreadPoolExecutor(max_workers=opts.threads) as pool:
        for i,(v,(row,d,a)) in enumerate(zip(sample,pool.map(compare,sample)),1):
            rows.append(row)
            distances.append(d)
            assoc.append(a)
            records.append(dict(key=stem(v),g=v['g'],cam=v['cam'],render=summary(d),ground=summary(a[:,2])))
            if len(rows)==len(groups[instant(v)]):
                save_sheet(rows,instant(v))
                rows.clear()
            if i%100==0:
                print('Compared',i,'views',flush=True)
    pts=np.vstack(assoc)
    np.savez(OUT/'render_road.npz',xy=pts[:,:2],d=pts[:,2])
    (OUT/'render_views.json').write_text(json.dumps(records,indent=2))
    stats=dict(views=len(records),sheets=len(groups),render=summary(np.concatenate(distances)),
               associated_ground=summary(pts[:,2]))
    (OUT/'render_metrics.json').write_text(json.dumps(stats,indent=2)+'\n')
    for name in ['reference.jpg','reference_check.npz','observations.npz','per_view.json']:
        shutil.copyfile(road/name,OUT/name)
    print(stats,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('--road-run',required=True)
    parser.add_argument('--site',type=Path,default=WORK/'site.npz')
    parser.add_argument('--threads',type=int,default=6)
    main(parser.parse_args())
