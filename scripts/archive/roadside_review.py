"""Build an offline comparison of the original scene, revised scene and drive."""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np

from mcity import ROOT
from mcity.camera import render_to_photo
from mcity.observe import index, patch, photo

STAGE = ROOT/'eval/stage1'


def key(v):
    return v['g'],v['cam']


def views(folder):
    return {key(v):v for v in json.loads((folder/'rendered.json').read_text())}


def missing(current,old,path):
    earlier = views(old)
    sample = [v for k,v in views(current).items() if k not in earlier]
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(sample,indent=1)+'\n')
    print(len(sample),'additional cameras required for the baseline')


def render(folder,v):
    g,c = key(v)
    a = cv2.imread(str(folder/f'g{g:05}_cam{c}.png'))
    if a is None:
        raise ValueError(f'Missing render {g} / {c} in {folder}')
    return render_to_photo(a,c)


def save(path,img):
    if not cv2.imwrite(str(path),img,[cv2.IMWRITE_JPEG_QUALITY,96]):
        raise ValueError(path)


def compare(current,old,extra):
    inputs = [current,old,extra]
    settings = [json.loads((p/'settings.json').read_text()) for p in inputs]
    for name in ('engine','backend','samples','max_bounces','transform','world'):
        assert len({s[name] for s in settings})==1,name
    def scene(settings):
        return next(h for f,h in settings['sha256'].items() if f.endswith('.blend'))
    assert scene(settings[1])==scene(settings[2])
    def version(record):
        import re
        name=next(k for k in record['sha256'] if k.endswith('.blend'))
        return re.search(r'(v[0-9]+)\.blend$',name).group(1)
    new,prior = version(settings[0]),version(settings[1])
    assert new!=prior
    (current/'versions.json').write_text(json.dumps([prior,new]))
    earlier = views(old)
    more = views(extra)
    indices = {key(v):i for i,v in enumerate(index()[0])}
    data = json.loads((ROOT/'layout/review/roadside_review.json').read_text())
    entries = []
    folder = current/'review'
    folder.mkdir(exist_ok=True)
    cv2.setNumThreads(1)

    def process(item):
        k,v = item
        g,c = k
        prev = earlier[k] if k in earlier else more[k]
        assert np.allclose(v['pose'],prev['pose']) and v['pinhole']==prev['pinhole']
        a = photo(indices[k])
        b = render(old if k in earlier else extra,v)
        d = render(current,v)
        hood = (a==0).all(axis=2)
        b[hood] = d[hood] = 0
        for crop in v['crops']:
            i = crop['number']
            title = crop['label'].replace('_',' ').capitalize()
            requested,note = None,''
            if i<=len(data):
                requested,title,note = data[i-1]
            elif i==26:
                title,note = 'Do not enter','Reverse of the stop sign at point 21.'
            if new=='v6':
                note = ''
                if crop['label'].startswith('stop') and crop['label']!='stop_ahead':
                    note = 'R1-1 · 30 inch octagon, ¾ inch border, 10 inch Series C capitals.'
                elif crop['label'].startswith('speed'):
                    note = 'R2-1 · 24 × 30 inch blank. Compare the spacing, letter height and numerals.'
                elif i in range(137,144):
                    note = 'The signal lamps stay off in the model. Compare the housings, visors and supports.'
                elif i in (118,119):
                    note = 'R15-1 · 48 × 9 inch crossbuck blades.'
            size = crop['pixels']
            for version,im in [('drive',a),(prior,b),(new,d)]:
                img = patch(im,crop['uv'],size*4//3,size)
                save(folder/f'{i}_{version}.jpg',img)
            entries.append(dict(number=i,title=title,note=note,requested=requested,xy=crop['xy'],
                                extra=k not in earlier,g=g,cam=c,pixels=size))

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(process,views(current).items()))
    entries.sort(key=lambda item:item['number'])
    assert [r['number'] for r in entries]==list(range(1,len(entries)+1))
    template = Path(__file__).with_name('roadside_review.html')
    page=template.read_text().replace('v4','__PRIOR__').replace('v5',new).replace('__PRIOR__',prior)
    (current/'review.html').write_text(page.replace('__ENTRIES__',json.dumps(entries)))
    paths = [template,Path(__file__),ROOT/'layout/review/roadside_review.json',ROOT/'scripts/measure/measure_work_signs.py',
             ROOT/'scripts/archive/roadside_check.py',ROOT/'scripts/archive/roadside_metrics.py',ROOT/'scripts/archive/roadside_survey.py',ROOT/'scripts/archive/roadside_candidates.py',
             *[p/'settings.json' for p in inputs],*[p/'rendered.json' for p in inputs]]
    hashes = {str(p.resolve().relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    (current/'analysis.json').write_text(json.dumps(hashes,indent=2)+'\n')
    print(len(entries),'registered crops')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('current',type=Path)
    parser.add_argument('--old',type=Path,required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--missing',type=Path)
    mode.add_argument('--extra',type=Path)
    args = parser.parse_args()
    if args.missing:
        missing(args.current,args.old,args.missing)
    else:
        compare(args.current,args.old,args.extra)
