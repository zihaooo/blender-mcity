"""Build the offline asset catalogue and align names between two scene inventories."""
import argparse
import csv
import json
import os
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment

from mcity import ROOT


def table(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def match(current, earlier):
    """Connected surface groups can be numbered differently after a mesh rebuild."""
    result={}
    for kind in {r['kind'] for r in current}:
        def items(rows):
            return [r for r in rows if r['kind']==kind]
        def positions(rows):
            return np.array([[float(r[k]) for k in ('x','y','z')] for r in rows])
        a,b=items(current),items(earlier)
        assert len(a)==len(b),kind
        cost=np.linalg.norm(positions(a)[:,None,:]-positions(b)[None,:,:],axis=2)
        for i,j in zip(*linear_sum_assignment(cost)):
            result[a[i]['object']]=b[j]['object']
    return result


def main(folder,review):
    parents=table(folder/'instances.csv')
    old=table(folder/'v5/instances.csv')
    links=match(parents,old)
    assert len(set(links.values()))==len(old)
    with (folder/'correspondence.csv').open('w',newline='') as file:
        out=csv.writer(file)
        out.writerow(['v6','v5'])
        out.writerows(sorted(links.items()))
    views=json.loads((review/'rendered.json').read_text())
    crops=[c for v in views for c in v['crops']]
    parts=defaultdict(list)
    roots=[]
    for row in table(folder/'objects.csv'):
        if row['object']==row['assembly']:
            roots.append(row)
        else:
            parts[row['assembly']].append([row[key] for key in
                ['object','collection','material','data_users','faces','source','data','legend']])
    assert len(roots)==len(parents)+3
    for r in roots:
        name=r['object']
        r['children']=parts[name]
        r['old']=links.get(name,'')
        # Only attribute a view by an actual position match. Locations for
        # extended runs use explicit targets near the middle of each run.
        nearby=[c['number'] for c in crops if np.linalg.norm(np.subtract(c['xy'],[float(r['x']),float(r['y'])]))<.06]
        r['views']=nearby if r['type']=='EMPTY' else []
    page=Path(__file__).with_name('catalogue.html').read_text()
    page=page.replace('__LIBRARY__',json.dumps(roots,separators=(',',':')).replace('</','<\\/'))
    page=page.replace('__OBJECTS__',os.path.relpath(review,folder)).replace('__ROOT__',os.path.relpath(ROOT,folder))
    (folder/'index.html').write_text(page)
    print(len(roots),'roots,',sum(len(r['children']) for r in roots),'parts,',
          sum(bool(r['views']) for r in roots),'roots with matching views')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('inventory',type=Path)
    parser.add_argument('--review',type=Path,required=True)
    args=parser.parse_args()
    main(args.inventory,args.review)
