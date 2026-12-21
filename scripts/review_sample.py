"""Keep S-iter intact and supplement it with the user's chosen backbone instants."""
import csv
import json
from mcity import ROOT, WORK, DRIVE
from mcity.camera import CAMS, pinhole

request=json.loads((ROOT/'layout/review.json').read_text())
sample=json.loads((WORK/'s_iter.json').read_text())
poses={(v['g'],v['cam']):v['pose'] for v in json.loads((WORK/'survey_views.json').read_text())}
with (DRIVE/'index/frames.csv').open() as f:
    rows={int(r['g']):r for r in csv.DictReader(f)}
seen={v['g'] for v in sample}
for g in request['additional_instants']:
    if g in seen:
        print('Already in S-iter',g)
        continue
    r=rows[g]
    assert r['backbone']=='1' and r['held_out']=='0'
    base=DRIVE/'chunks'/r['chunk']/'processed/native/000'
    for cam in CAMS:
        file=f"{int(r['t']):03d}_{cam}.png"
        assert (base/'images'/file).is_file()
        sample.append(dict(g=g,cam=cam,base=str(base.relative_to(DRIVE)),file=file,
                           pose=poses[g,cam],pinhole=pinhole(cam)))
    seen.add(g)
assert len(sample)==len(set((v['g'],v['cam']) for v in sample))
(WORK/'review.json').write_text(json.dumps(sample))
print(len(sample),'unique images',len(seen),'instants')
