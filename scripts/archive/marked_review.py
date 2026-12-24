"""Prepare the extra SfM views, then compare the marked sites in both scenes."""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]/d) for d in ('measure', 'score')]
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path

import cv2
import numpy as np

from check_controls import sample_boundary
from mcity import BACKBONE, ROOT, WORK
from mcity.camera import project, render_to_photo
from mcity.ground import surface
from object_views import Drive, photo


def read(path):
    return json.loads(path.read_text())


def save(path, im):
    if not cv2.imwrite(str(path), im, [cv2.IMWRITE_JPEG_QUALITY, 96]):
        raise IOError(path)


def contact_sheets(folder, entries, views, choices, versions, ground):
    """One representative drive image per box, with matching prior and new crops."""
    assert len(entries) == 4*len(choices)
    rows = []
    for i,choice in enumerate(choices):
        assert 1 <= choice <= 3
        item = entries[4*i+choice]
        view = views[3*i+choice-1]
        xy = np.array(item['xy'])
        point = np.r_[xy,ground(xy)+.035]
        uv = project(point[None],np.array(view['pose']),view['cam'])[0][0]
        x,y = np.clip(np.rint(uv-item['box'][:2]-[495,222]),0,[210,450]).astype(int)
        tiles = []
        for key in versions:
            path = folder/'review'/f"{item['number']}_{key}.jpg"
            patch = cv2.imread(str(path))[y:y+450,x:x+990]
            tile = cv2.resize(patch,(495,225),interpolation=cv2.INTER_AREA)
            label = f"{item['site']:02}   g{view['g']:05}   cam{view['cam']}" if key=='drive' else key
            for colour,thick in [((0,0,0),3),((255,255,255),1)]:
                cv2.putText(tile,label,(8,22),0,.53,colour,thick,cv2.LINE_AA)
            tiles.append(tile)
        rows.append(np.hstack(tiles))
        if len(rows)==10 or i==len(choices)-1:
            save(folder/f'cameras{i//10+1}.jpg',np.vstack(rows))
            rows.clear()


def plan(survey, xy, edges, span, hardware=None):
    # Match the survey's pixel centres and the one-row north offset.
    u, v = (np.array(xy) - [-45,373])*[25,-25] - [0,1]
    w = 25*span
    patch = cv2.getRectSubPix(survey,(w,3*w//4),(u,v))
    base = cv2.resize(patch, (1000,750), interpolation=cv2.INTER_CUBIC)
    yield base
    for index,version in enumerate(edges):
        overlay = base.copy()
        for lines, colour in zip(version, [(0,205,255), (246,233,0)]):
            local = lines[:,:,:2]-xy
            near = np.all(abs(local) < [span/2+2,span*3/8+2],axis=(1,2))
            uv = np.rint(local[near]*[1000/span,-1000/span]+[499.5,374.5]).astype('i')
            cv2.polylines(overlay,list(uv),False,colour,2,cv2.LINE_AA)
        if index==1 and hardware=='divider':
            divider = read(ROOT/'layout/placements/site.json')['divider']
            def local_pixel(point):
                return np.rint((point-xy)*[1000/span,-1000/span]+[499.5,374.5]).astype('i')
            a,b = np.array(divider['ends'])
            normal = (b-a)[::-1]*[-1,1]*(divider['width']/2/np.linalg.norm(b-a))
            bounds = local_pixel(np.array([a-normal,b-normal,b+normal,a+normal]))
            cv2.polylines(overlay,[bounds],True,(0,121,255),3,cv2.LINE_AA)
            for p in local_pixel(np.array(divider['posts'])):
                cv2.circle(overlay,p,9,(0,121,255),3,cv2.LINE_AA)
        yield overlay


def plans(survey, site, edges, span):
    # Retain the resolution of the short plans even for a 62 m long
    # annotation. Adjacent north-up strips overlap by two metres.
    n = site.get('strips',1)
    if n == 1:
        yield from plan(survey,site['xy'],edges,span,site.get('hardware'))
        return
    width = 1000//n
    assert width*n==1000 and width%2==0
    strips = []
    for i in range(n):
        xy = np.array(site['xy'])+[0,(i-(n-1)/2)*(span*.75-2)]
        strip = [a[:,500-width//2:500+width//2] for a in plan(survey,xy,edges,span)]
        strips.append(strip)
    for images in zip(*strips,strict=True):
        full = np.hstack(images)
        for i in range(n):
            x = i*width
            if i:
                cv2.line(full,(x,0),(x,749),(35,29,15),4)
            cv2.rectangle(full,(x+8,701),(x+146,741),(35,29,15),-1)
            cv2.putText(full,f'{i+1} / {n}    N ^',(x+16,729),0,.66,(235,240,250),2,cv2.LINE_AA)
        yield full


def compare(args, sites, views):
    cv2.setNumThreads(1)
    # Drive.view uses a tuple for the pinhole grid. Compare both sides
    # in the JSON representation that Blender actually receives.
    expected = json.loads(json.dumps(views))
    for folder in (args.old,args.new):
        assert read(folder/'rendered.json') == expected
    settings = [read(folder/'settings.json') for folder in (args.old,args.new)]
    assert all(s['backend']=='OPTIX' and s['engine']=='CYCLES' for s in settings)
    assert settings[0]['samples']==settings[1]['samples']
    survey = cv2.imread(str(args.survey))
    edges = [sample_boundary(path,details=True) for path in (args.before_site,WORK/'site.npz')]
    output = args.new/'review'
    output.mkdir(exist_ok=True)
    ground = surface()
    entries = []
    tasks = []

    prior, current = f'v{args.version-1}', f'v{args.version}'
    def crops(number, images):
        for key, image in zip(('drive',prior,current),images,strict=True):
            save(output/f'{number}_{key}.jpg',image)

    for site in sites:
        number = len(entries)+1
        xy = site['xy']
        title = f"{site['id']:02}  {site['title']}"
        item = dict(xy=xy,note=site['note'],site=site['id'])
        span = site.get('span',args.span)
        crops(number,plans(survey,site,edges,span))
        entries.append(dict(item,number=number,title='Plan · '+site['title'],group=title,
                            plan=True,span=span,strips=site.get('strips',1),region=site.get('box')))
        for i in range(3):
            view = views[len(tasks)]
            cam = view['cam']
            z = float(ground(np.asarray(xy)))+.045
            uv = project(np.array([[*xy,z]]),np.array(view['pose']),cam)[0][0]
            # Retain context around the address even in close views.
            w, h = 1200, 900
            x, y = np.clip(np.rint(uv-[w/2,h*.60]),0,[1920-w,1200-h]).astype(int)
            n = len(entries)+1
            entries.append(dict(item,number=n,title=site['title']+f' · {i+1}',pixels=h,
                                g=view['g'],cam=cam,box=[int(x),int(y),w,h]))
            tasks.append((n,view,x,y))

    def render_crops(task):
        n,v,x,y = task
        path = f"g{v['g']:05}_cam{v['cam']}.png"
        real = photo(v)
        images = [real]
        for folder in (args.old,args.new):
            im = render_to_photo(cv2.imread(str(folder/path)),v['cam'])
            im[(real==0).all(axis=2)] = 0
            images.append(im)
        crops(n,[im[y:y+900,x:x+1200] for im in images])

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(render_crops,tasks))
    page = Path(__file__).with_name('roadside_review.html').read_text()
    page = page.replace('v5',current).replace('v4',prior).replace('Model review','Layout review')
    page = page.replace('roadside object','location').replace('between objects','between views')
    page = page.replace('href="overview.png">Site overview ↗',f'href="index.html">All {len(sites)} locations ↗')
    page = page.replace('Each triplet uses a single camera pose, lens model and crop.',
                        'Camera comparisons use a single pose, lens model and crop. Plans use a rectified photo survey.')
    index = Path(__file__).with_name('marked_index.html').read_text()
    if any('span' in s for s in sites):
        index = index.replace('Each plan covers __SPAN__ metres with north up.',
                              'North is up. Numbered highway strips run from south to north, left to right.')
    index = index.replace('__PRIOR__',prior).replace('__CURRENT__',current)
    index = index.replace('__COUNT__',str(len(sites))).replace('__SPAN__',f'{args.span} × {3*args.span//4}')
    map_data = None
    if args.map:
        config = read(args.map)
        h,w = cv2.imread(str(args.reference)).shape[:2]
        assert [w,h] == config['size']
        assert sorted(i for r in config['regions'] for i in r['sites']) == sorted(s['id'] for s in sites)
        assert all(len(r['sites']) == len(r['labels']) for r in config['regions'])
        contact_sheets(args.new,entries,views,config['camera_choices'],('drive',prior,current),ground)
        map_data = dict(config,image=os.path.relpath(args.reference,args.new))
    index = index.replace('__MAP__',json.dumps(map_data))
    for filename, template in [('review.html',page),('index.html',index)]:
        (args.new/filename).write_text(template.replace('__ENTRIES__',json.dumps(entries)))
    (args.new/'comparison.json').write_text(json.dumps(entries,indent=2)+'\n')
    inputs = [Path(__file__),Path(__file__).with_name('marked_index.html'),
              Path(__file__).with_name('roadside_review.html'),args.sites,args.survey,
              args.map,args.reference,args.before_site,WORK/'site.npz']
    if any(s.get('hardware') for s in sites):
        inputs.append(ROOT/'layout/placements/site.json')
    hashes = {os.path.relpath(path,ROOT): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in inputs if path}
    (args.new/'analysis.json').write_text(json.dumps(hashes,indent=2)+'\n')
    print(len(sites),'survey plans and',len(tasks),'camera comparisons')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sites',type=Path,default=ROOT/'layout/review/marked_sites.json')
    p.add_argument('--survey',type=Path,default=WORK/'survey.png')
    p.add_argument('--map',type=Path,help='Overview regions in registered reference pixels')
    p.add_argument('--reference',type=Path)
    p.add_argument('--version',type=int,default=8)
    p.add_argument('--span',type=int,choices=(12,16),default=16)
    p.add_argument('--select',type=Path)
    p.add_argument('--before-site',type=Path)
    p.add_argument('--old',type=Path)
    p.add_argument('--new',type=Path)
    opts = p.parse_args()
    if bool(opts.map) != bool(opts.reference):
        p.error('Use --map with --reference')
    sites = read(opts.sites)
    drive = Drive()
    excluded = set(np.load(BACKBONE/'sfm_backbone.npz')['g']) | {v['g'] for v in read(WORK/'review.json') if v.get('drive','fns')=='fns'}
    keys = [(g,c) for s in sites for g,c in s['views'][:3]]
    assert len(set(keys)) == len(sites)*3
    assert all(k in drive.ids and k[0] not in excluded for k in keys)
    views = [drive.view(k) for k in keys]
    if opts.select:
        opts.select.write_text(json.dumps(views))
    else:
        if not all((opts.before_site,opts.old,opts.new)):
            p.error('Specify --select or all of --before-site, --old and --new')
        compare(opts,sites,views)
