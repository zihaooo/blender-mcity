"""Build a local, matched detail viewer with an assembly-by-assembly comparison."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import cv2
from mcity import ROOT
from catalogue import table


def read(path):
    return json.loads(path.read_text())


def build(args):
    folder = args.inventory
    prior = args.old_inventory
    versions = ['v'+str(args.version-1),'v'+str(args.version)]
    crops = read(folder/'sightlines.json')
    keys = {r[versions[1]]:r[versions[0]] for r in table(folder/'correspondence.csv')}
    stats = [{r['assembly']:r for r in table(d/'contours.csv')} for d in (prior,folder)]
    assert set(keys)==set(crops)==set(stats[1])
    index = []
    with (folder/'changes.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['assembly','previous','visible_views','contour_pixels',
                         'previous_within_5px','current_within_5px','change_percentage_points'])
        for name in sorted(crops):
            old = stats[0].get(keys[name],{}).get('within_5px')
            new = stats[1][name]
            score = new['within_5px']
            change = round(100*(float(score)-float(old)),2) if old and score else None
            writer.writerow([name,keys[name],new['views'],new['samples'],old,score,change])
            items = [[v.get('detail','View')+' · '+v['key']+' · cam'+str(v['cam']),
                      'crops/'+name+'_'+str(i)+'_',name] for i,v in enumerate(crops[name])]
            index.append([name,items,change,int(new['samples']),int(new['views'])])
    index.sort(key=lambda row: (row[2] is None, row[2],row[0]))
    if args.picks:
        examples = []
        for i,(key,name,label,box) in enumerate(read(args.picks)):
            x,y,w,h=box
            prefix='crops/detail_'+str(i)+'_'
            for tag,directory,ext in [('drive',args.current,''),(versions[0],args.prior,'_render'),
                                      (versions[1],args.current,'_render')]:
                im=cv2.imread(str(directory/'native'/(key+ext+'.jpg')))
                assert im is not None and im.shape[:2]==(1200,1920)
                tile=im[y:y+h,x:x+w]
                assert tile.shape[:2]==(h,w)
                if not cv2.imwrite(str(folder/(prefix+tag+'.jpg')),tile,[cv2.IMWRITE_JPEG_QUALITY,97]):
                    raise IOError(key)
            examples.append([key.replace('_cam',' · cam')+'  /  '+label,prefix,name])
        index.insert(0,['Selected details',examples,None,None,None])
    template = Path(__file__).with_suffix('.html')
    page = template.read_text().replace('__DATA__',json.dumps([versions,index],separators=(',',':')))
    (folder/'details.html').write_text(page)
    page = (folder/'index.html').read_text()
    if 'href="details.html"' not in page:
        page = page.replace('<nav>','<nav><a href="details.html">Compare details</a>')
        (folder/'index.html').write_text(page)
    sources = [Path(__file__),template,folder/'contours.csv',prior/'contours.csv',
               folder/'sightlines.json',folder/'changes.csv']
    if args.picks:
        sources.append(args.picks)
    hashes = {os.path.relpath(p,ROOT):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    (folder/'detail_versions.json').write_text(json.dumps(hashes,indent=2))
    print(len(crops),'assemblies,',sum(len(row[1]) for row in index),'comparisons including selections')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version',type=int,required=True)
    for name in ('inventory','old-inventory','prior','current'):
        p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--picks',type=Path)
    build(p.parse_args())
