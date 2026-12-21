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
from mcity import ROOT, WORK, DRIVE
from mcity.camera import CAMS, render_to_photo, warp_grid


def projected(edges, pose, cam):
    # Draw *both* versions with the same field of view, native distortion
    # and line widths. These lines show geometry even behind occluders.
    overlay = np.zeros((1200,1920,4),np.uint8)
    for data,colour in zip(edges,[(0,205,255,255),(246,233,0,255)]):
        line = curves(data,pose,cam)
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
    g,cam = view['g'],view['cam']
    p = np.array(view['pose'])
    key = f'g{g:05}_cam{cam}'
    base = DRIVE/view['base']
    path = OUT/'native'
    mask = cv2.imread(str(base/'ego_masks'/f'{cam}.png'),0)!=0
    if not args.only_renders:
        photo = cv2.imread(str(base/'images'/view['file']))
        photo[mask] = 0
        assert cv2.imwrite(str(path/(key+'.jpg')),photo,[cv2.IMWRITE_JPEG_QUALITY,94])
        for tag,edges in datasets.items():
            sheet = projected(edges,p,cam)
            sheet[mask] = 0
            assert cv2.imwrite(str(path/(key+'_'+tag+'.png')),sheet,[cv2.IMWRITE_PNG_COMPRESSION,1])
    if not args.only_photos:
        image = OUT/(key+'.png')
        verify_png(image,args.wait)
        corrected = render_to_photo(cv2.imread(str(image)),cam)
        corrected[mask] = 0
        assert cv2.imwrite(str(path/(key+'_render.jpg')),corrected,[cv2.IMWRITE_JPEG_QUALITY,94])


def build_index():
    manifest=[]
    for v in sample:
        g,c = v['g'],v['cam']
        p = np.array(v['pose'])
        # The orthographic overview is 440 m high, centred at (76,161).
        x,y = p[:2,3]
        a = np.degrees(np.arctan2(*p[:2,2]))
        manifest.append([g,c,round(x,2),round(y,2),round(a,1)])
    data = dict(views=manifest, review=json.loads((ROOT/'layout/review.json').read_text()),
                controls=json.loads((OUT.parent/args.road_run/'controls.json').read_text()),
                before=bool(args.before_site),road=args.road_run)
    template = Path(__file__).with_name('inspection.html').read_text()
    (OUT/'review.html').write_text(template.replace('__DATA__',json.dumps(data,separators=(',',':'))))
    paths=[Path(__file__),Path(__file__).with_name('inspection.html'),ROOT/'scripts/review_evidence.py',
           ROOT/'scripts/check_controls.py',
           ROOT/'scripts/compare.py',ROOT/'scripts/confidence.py',OUT/'s_iter.json',WORK/'site.npz']
    if args.before_site:
        paths.append(args.before_site)
    versions={str(f.resolve().relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    (OUT/'analysis.json').write_text(json.dumps(versions,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('--road-run',required=True)
    parser.add_argument('--before-site',type=Path)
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
    assert len(sample)==len(set((v['g'],v['cam']) for v in sample))
    (OUT/'native').mkdir(exist_ok=True)
    if not args.index:
        cv2.setNumThreads(1)
        datasets={'current':sample_boundary(WORK/'site.npz',details=True)}
        if args.before_site:
            datasets['earlier']=sample_boundary(args.before_site,details=True)
        if not args.only_photos:
            for cam in CAMS:
                warp_grid(cam)
        with ThreadPoolExecutor(max_workers=args.threads) as pool:
            for i,_ in enumerate(pool.map(prepare,sample),1):
                if not i%100:
                    print(i,'views',flush=True)
    if not args.only_photos:
        build_index()
