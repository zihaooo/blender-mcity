"""Triangulate surveyed features and fit the two faces of each crossing from native images."""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]/d) for d in ('measure', 'score')]
import argparse
import json
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

from mcity import ROOT, WORK
from mcity.camera import calibration
from object_views import Drive, photo

SURVEY = ROOT/'layout/placements'
SEED = dict(west=(67.95, 66.62, 2.64, 46), east=(79.36, 54.46, 2.56, 49))


@lru_cache(None)
def lens(cam):
    return calibration(cam)


def project(xyz, v):
    pose = np.array(v['pose'])
    pc = (np.atleast_2d(xyz)-pose[:3, 3]) @ pose[:3, :3]
    return cv2.projectPoints(pc, np.zeros(3), np.zeros(3), *lens(v['cam']))[0][:, 0]


def axes(deg):
    a = np.deg2rad(deg)
    return np.array([np.sin(a), np.cos(a), 0]), np.array([-np.cos(a), np.sin(a), 0])


def solve(fun, x):
    return least_squares(fun, x, loss='soft_l1', f_scale=1.8).x


def measure(drive, records, start):
    def error(x):
        return np.concatenate([project(x, drive.view((g, c)))[0]-[u, v] for g,c,u,v in records])
    pt = solve(error, start)
    return dict(xyz=pt.round(4).tolist(),
                errors_px=np.linalg.norm(error(pt).reshape(-1, 2), axis=1).round(2).tolist())


def cabinet(drive, records, top):
    def error(x):
        az, w, d = x
        f,r = axes(az)
        corners = [top+f*i*d/2+r*j*w/2 for i in [-1,1] for j in [-1,1]]
        def limits(v):
            u = project(corners, v)[:, 0]
            return np.array([u.min(), u.max()])
        return np.concatenate([limits(drive.view((g, c)))-[l, r] for g,c,l,r in records])
    fit = solve(error, [135 if top[0]<70 else 45, .62, .45])
    return dict(bearing_width_depth=fit.round(4).tolist(), edges_px=error(fit).round(2).tolist())


def corners(params, side, low):
    x, y, az, z, gap, offset = params
    f, r = axes(az)
    center = np.array([x, y, z-low*gap]) + side*offset*f
    uv = np.array([[-1,1],[1,1],[1,-1],[-1,-1]])*[.4572,.2286] if low else (
        np.array([[0,1],[1,0],[0,-1],[-1,0]])*.9144/np.sqrt(2))
    return center+uv[:, :1]*r+uv[:, 1:]*[0,0,1]


def yellow(image):
    # Chromaticity rejects bright sky and white metal. Include the shadowed back face.
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (17, 135, 38), (39, 255, 255))


def contour(mask, expected):
    ref = expected.astype('f')
    area = cv2.contourArea(ref)
    best, result = 0, None
    for line in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        hull = cv2.convexHull(line)
        a = cv2.contourArea(hull)
        if not .5*area < a < 1.65*area:
            continue
        overlap = cv2.intersectConvexConvex(hull, ref)[0] / (a+area)
        if overlap > max(.27, best):
            result, best = line[:, 0], overlap
    return result


def distances(line, poly):
    edge = np.roll(poly, -1, axis=0)-poly
    delta = line[:, None]-poly
    t = (delta*edge).sum(axis=2)/(edge**2).sum(axis=1)
    return np.linalg.norm(delta-edge*np.clip(t,0,1)[:,:,None], axis=2).min(axis=1)


def fit_panels(drive, start, excluded, pole):
    observations = []
    target = np.array([*start[:2],start[3]-.4])
    seen = [[], []]
    for row in sorted(drive.candidates(target, 2, 21), key=lambda r:-r['score']):
        key = row['g'], row['cam']
        if key in excluded or row['score'] < 52:
            continue
        a = row['az']
        if all(any(abs((a-b+180)%360-180)<2.5 for b in group) for group in seen):
            continue
        dot = np.cos(np.radians(a-start[2]))
        if abs(dot)<.44:
            continue
        side = np.sign(dot)
        v = drive.view(key)
        mask = cv2.morphologyEx(yellow(photo(v)),cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
        for low in (0,1):
            if any(abs((a-b+180)%360-180)<2.5 for b in seen[low]):
                continue
            expected = project(corners(start, side, low), v)
            if not ((expected > 5).all() and (expected < [1915,1195]).all()):
                continue
            line = contour(mask, expected)
            if line is not None:
                observations.append((v,side,low,line[np.arange(80)*len(line)//80]))
                seen[low].append(a)
    # Plaques can rotate on independent straps. Fitting them as one plane biases both yaws.
    result = {}
    for low, name in enumerate(('walker','arrow')):
        items = [(v,s,line) for v,s,l,line in observations if l==low]
        def error(x):
            return np.array([distances(line, project(corners([*x[:2],x[2] if s>0 else x[5],x[3],0,x[4]],s,low),v))
                             for v,s,line in items])
        def residual(x):
            # One center per level. Faces clamp to opposite sides of a 4.5-inch tube.
            center = pole[0]+(pole[1]-pole[0])*(x[3]-pole[0,2])/(pole[1,2]-pole[0,2])
            prior = np.r_[(x[:2]-center[:2])/.012, (x[4]-.083)/.012]
            return np.r_[error(x).ravel(), np.tile(prior, 160)]
        x0 = [*start[:3], start[3]-low*start[4], .09, start[2]]
        x = solve(residual, x0)
        result[name] = dict(x_y_front_z_offset_reverse_axis=x.round(4).tolist(), observations=[
            dict(g=v['g'], cam=v['cam'], median_px=round(float(np.median(e)),2))
            for (v,s,_),e in zip(items,error(x))])
    return result


def fit_widths(drive, records, panels):
    """Fit each face using span lengths independent of the image centre.
    Rows contain g, cam, side, pedestrian and arrow spans in native pixels.
    The rounded corners trim the extent of each theoretical polygon.
    """
    for low, label in enumerate(('walker','arrow')):
        part = panels[label]
        x,y,front,z,offset,rear = part['x_y_front_z_offset_reverse_axis']
        for side, axis in [(1,'front'), (-1,'rear')]:
            selected = [(drive.view((g,c)), (w2 if low else w1))
                        for g,c,s,w1,w2 in records if s==side]
            def residual(a):
                poly = corners([x,y,a[0],z,0,offset],side,low)
                factor = .987 if low else .976
                return np.array([np.ptp(project(poly,v)[:,0])*factor-width for v,width in selected])
            candidates = [solve(residual, [trial]) for trial in range(30,71,10)]
            angle = min(candidates, key=lambda a: np.linalg.norm(residual(a)))
            part[axis+'_width_fit'] = dict(axis_deg=round(float(angle[0]),2),
                                          errors_px=residual(angle).round(2).tolist())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--exclude', type=Path, required=True, help='Review poses excluded from automatic contour fit only')
    args = parser.parse_args()
    excluded = {(v['g'],v['cam']) for v in json.loads(args.exclude.read_text())}
    args.out.mkdir(exist_ok=True, parents=True)
    drive = Drive()
    observations = json.loads((SURVEY/'crossing_landmarks.json').read_text())
    for name,(x,y,z,az) in SEED.items():
        result = {}
        for key in ('plinth','socket','solar','lid','sill'):
            result[key] = measure(drive, observations[name+'_'+key], [x,y,z+2])
        result['cabinet'] = cabinet(drive, observations[name+'_left_right'], result['lid']['xyz'])
        pole = np.array([result[k]['xyz'] for k in ('plinth','socket')])
        panels = fit_panels(drive, [x,y,az,z+3.19,.984,.10], excluded, pole)
        fit_widths(drive, observations[name+'_widths'], panels)
        result['panels'] = panels
        for label, fit in panels.items():
            print(name, label,fit['x_y_front_z_offset_reverse_axis'], len(fit['observations']))
        (args.out/(name+'.json')).write_text(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
