"""Build a local, native-resolution photo and mesh inspector for one evaluation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
import cv2
import numpy as np

from check_controls import sample_boundary, curves
from mcity import ROOT, WORK
from mcity.camera import view_files, view_camera, render_to_photo, warp_grid
from mcity.review import instant, instants, stem


def projected(edges, pose, cam, intrinsics):
    # Draw *both* versions with the same field of view, native distortion
    # and line widths. These lines show geometry even behind occluders.
    overlay = np.zeros((1200,1920,4),np.uint8)
    for data,colour in zip(edges,[(0,205,255,255),(246,233,0,255)]):
        line = curves(data,pose,cam,intrinsics)
        inside = ((line>[-25,-25]) & (line<[1945,1225])).all(axis=2).any(axis=1)
        pixels = np.rint(line[inside]).astype(np.int32)
        if len(pixels):
            cv2.polylines(overlay, list(pixels), False, colour, 2)
    return overlay


def verify_png(path, wait):
    deadline = time.monotonic()+wait
    while True:
        if path.exists() and path.stat().st_size>24:
            with path.open('rb') as file:
                file.seek(-8,2)
                if file.read(4)==b'IEND':
                    return
        if time.monotonic()>=deadline:
            raise ValueError(f'Incomplete render {path}')
        time.sleep(1)


def prepare(view):
    cam = view['cam']
    p = np.array(view['pose'])
    key = stem(view)
    filename, mask, _ = view_files(view)
    mask = mask != 0
    path = OUT/'native'
    if not args.only_renders:
        photo = cv2.imread(str(filename))
        photo[mask] = 0
        assert cv2.imwrite(str(path/(key+'.jpg')),photo,[cv2.IMWRITE_JPEG_QUALITY,94])
        for tag,edges in datasets.items():
            sheet = projected(edges,p,cam,view_camera(view))
            sheet[mask] = 0
            assert cv2.imwrite(str(path/(key+'_'+tag+'.png')),sheet,[cv2.IMWRITE_PNG_COMPRESSION,1])
    if not args.only_photos:
        image = OUT/(key+'.png')
        verify_png(image,args.wait)
        corrected = render_to_photo(cv2.imread(str(image)),cam,view_camera(view))
        corrected[mask] = 0
        assert cv2.imwrite(str(path/(key+'_render.jpg')),corrected,[cv2.IMWRITE_JPEG_QUALITY,94])


def build_index():
    manifest=[]
    for v in sample:
        c = v['cam']
        p = np.array(v['pose'])
        # The orthographic overview is 440 m high, centred at (76,161).
        x,y = p[:2,3]
        a = np.degrees(np.arctan2(*p[:2,2]))
        manifest.append([instant(v), c, round(x,2), round(y,2), round(a,1)])
    flagged = []
    for drive, file in [('fns', 'review.json'), ('n24', 'n24_review.json')]:
        config = json.loads((ROOT/'layout'/file).read_text())
        def key(g):
            return instant(dict(drive=drive, g=g))
        flagged.extend([key(g),c] for g,c in config['regression_views'] if key(g) in groups)

    extra = json.loads((ROOT/'layout/review/review.json').read_text())['additional_instants']
    controls = OUT.parent/args.road_run/'controls.json'
    areas = json.loads((ROOT/'layout/review/review_areas.json').read_text())
    available = {(instant(v),v['cam']) for v in sample}
    for area in areas:
        area['views'] = [r for r in area['views'] if tuple(r) in available]
    def version(folder):
        settings = json.loads((folder/'settings.json').read_text())
        return next((Path(k).stem.split('_')[-1] for k in settings['sha256'] if k.endswith('.blend')),folder.name)
    data = dict(views=manifest, flagged=flagged, extra=extra, version=version(OUT),
                other=version(OUT.parent/args.paired_run) if args.paired_run else None,
                areas=[a for a in areas if a['views']], paired=args.paired_run, inventory=args.inventory,
                controls=json.loads(controls.read_text())['controls'] if controls.exists() else [],
                before=bool(args.before_site),road=args.road_run)
    template = Path(__file__).with_name('inspection.html').read_text()
    (OUT/'review.html').write_text(template.replace('__DATA__',json.dumps(data,separators=(',',':'))))
    paths=[Path(__file__),Path(__file__).with_name('inspection.html'),ROOT/'scripts/archive/review_evidence.py',
           ROOT/'scripts/archive/check_controls.py',
           ROOT/'scripts/archive/compare.py',ROOT/'scripts/score/confidence.py',OUT/'s_iter.json',args.site,
           ROOT/'src/mcity/review.py',ROOT/'src/mcity/camera.py',ROOT/'src/mcity/n24.py',
           ROOT/'scripts/score/review_sample.py',ROOT/'scripts/archive/photo_check.py',
           ROOT/'layout/review/review_areas.json', ROOT/'layout/review/review.json', ROOT/'layout/review/n24_review.json']
    if args.before_site:
        paths.append(args.before_site)
    versions={str(f.resolve().relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    (OUT/'analysis.json').write_text(json.dumps(versions,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('--road-run',required=True)
    parser.add_argument('--paired-run',help='Sibling run with the same views for direct version switching')
    parser.add_argument('--inventory',help='Sibling assembly inventory')
    parser.add_argument('--before-site',type=Path)
    parser.add_argument('--site',type=Path,default=WORK/'site.npz')
    parser.add_argument('--wait',type=int,default=0,help='Seconds to wait per render if Blender is still writing')
    parser.add_argument('--threads',type=int,default=5)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--only-photos',action='store_true')
    mode.add_argument('--only-renders',action='store_true')
    mode.add_argument('--index',action='store_true')
    args=parser.parse_args()
    OUT=ROOT/'eval/stage1'/args.run
    sample=json.loads((OUT/'s_iter.json').read_text())
    assert sample==json.loads((OUT.parent/args.road_run/'s_iter.json').read_text())
    groups=instants(sample)
    if args.paired_run:
        assert sample==json.loads((OUT.parent/args.paired_run/'s_iter.json').read_text())
    (OUT/'native').mkdir(exist_ok=True)
    if not args.index:
        cv2.setNumThreads(1)
        datasets={'current':sample_boundary(args.site,details=True)}
        if args.before_site:
            datasets['earlier']=sample_boundary(args.before_site,details=True)
        if not args.only_photos:
            for cam, camera in {(v['cam'], view_camera(v)) for v in sample}:
                warp_grid(cam, camera)
        with ThreadPoolExecutor(max_workers=args.threads) as pool:
            for i,_ in enumerate(pool.map(prepare,sample),1):
                if not i%100:
                    print(i,'views',flush=True)
    if not args.only_photos:
        build_index()
