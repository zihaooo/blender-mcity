"""Contact sheets and integrity checks for the native camera inspector."""
import argparse
import hashlib
import json

import cv2
import numpy as np

from mcity import ROOT, WORK
from mcity.camera import CAMS
from mcity.review import instant, instants, stem


def read(name):
    return json.loads(name.read_text())


def image(filename, size=None):
    data = cv2.imread(str(filename),cv2.IMREAD_UNCHANGED)
    if data is None:
        raise ValueError(filename)
    if size:
        assert data.shape==size, (filename,data.shape)
    return data


def save(name,pixels):
    if not cv2.imwrite(str(name),pixels,[cv2.IMWRITE_JPEG_QUALITY,95]):
        raise IOError(name)


def overlay(photo, path):
    lines = image(path,(1200,1920,4))
    out = photo.copy()
    # Widen both for reduced-size contact sheets only.
    color = cv2.dilate(lines,np.ones((2,2),np.uint8))
    drawn = color[:,:,3]>0
    out[drawn] = color[drawn,:3]
    return out


def text(tile, words, point, size=.6, color=(251,247,242)):
    cv2.putText(tile,words,point,cv2.FONT_HERSHEY_SIMPLEX,size,color,1,cv2.LINE_AA)


def contact(out, views, render):
    names = ['Drive photo','Cycles   /   OptiX','Overlay   /   46% render'] if render else [
        'Drive photo','Earlier geometry','Revised geometry']
    w, h = 860, 292
    sheet = np.full((len(views)*(h+10)+96,3*(w+10)+10,3),(34,22,11),np.uint8)
    title = 'Rendered scene' if render else 'Road boundaries and markings'
    text(sheet,'MCITY     /     Stage 1     /     '+title,(14,34),.82)
    for j,col in enumerate(names):
        text(sheet,col,(14+j*(w+10),75),.7,(208,198,177))
    for i,view in enumerate(views):
        key = stem(view)
        g,c = view['g'], view['cam']
        photo = image(out/'native'/(key+'.jpg'),(1200,1920,3))
        if render:
            current = image(out/'native'/(key+'_render.jpg'),photo.shape)
            images = [photo,current,cv2.addWeighted(photo,.54,current,.46,0)]
        else:
            images = [photo]+[overlay(photo,out/'native'/(key+'_'+tag+'.png')) for tag in ('earlier','current')]
        for j,frame in enumerate(images):
            y = 90+i*(h+10)
            x = 10+j*(w+10)
            tile = sheet[y:y+h,x:x+w]
            start = 415 if render and (g,c) not in [(2973,2),(3955,1)] else 540
            if c==5:
                start-=100
            crop = frame[start:start+round(h*1920/w)]
            tile[:]=cv2.resize(crop,(w,h),interpolation=cv2.INTER_AREA)
            if j==0:
                tile[:29,:223]=[34,22,11]
                text(tile,f'{instant(view)}   /   cam {c}',(5,20),.59)
    save(out/('flagged.jpg' if render else 'before_after.jpg'),sheet)


def additional(out, requested):
    rows = []
    for g in requested:
        sheet = image(out/'sheets'/f'g{g:05}.jpg',(2000,1920,3))
        row = np.full((181,5*402+90,3),(34,22,11),np.uint8)
        text(row,f'g{g:05}',(4,87),.53)
        for i,c in enumerate(CAMS):
            y = i*400+118
            tile = sheet[y:y+280,1280:]
            x = 90+i*402
            row[:175,x:x+400] = cv2.resize(tile,(400,175),interpolation=cv2.INTER_AREA)
        rows.append(row)
    header = np.full((62,rows[0].shape[1],3),(34,22,11),np.uint8)
    for i,c in enumerate(CAMS):
        text(header,f'Camera {c}   /   Overlay',(90+402*i,39))
    save(out/'requested.jpg',np.vstack([header]+rows))


def validate(out,road,review):
    views = read(out/'s_iter.json')
    assert views == read(out/'rendered.json') == read(road/'s_iter.json')
    assert views[:615] == read(WORK/'s_iter.json')
    assert views == read(WORK/'review.json')
    groups = instants(views)
    assert all(f'g{g:05}' in groups for g in review['additional_instants'])
    assert len(views) == 963 and len(groups) == 183
    check = read(out/'render_views.json')
    layout = read(out/'per_view.json')
    assert [v['key'] for v in check] == [stem(v) for v in views] == [r[4] for r in layout]
    for area in read(ROOT/'layout/review/review_areas.json'):
        for t,c in area['views']:
            assert any(v['cam']==c for v in groups[t])
    for name,group in groups.items():
        for path,width in [(out/'sheets'/(name+'.jpg'),1920),(road/(name+'.jpg'),1280)]:
            image(path,(len(group)*400,width,3))
    for v in views:
        key = stem(v)
        paths = [out/(key+'.png')] + [out/'native'/(key+tail)
            for tail in ('.jpg','_current.png','_render.jpg','_earlier.png')]
        for path in paths:
            with path.open('rb') as f:
                f.seek(-12,2)
                end = f.read()
                assert end.endswith(b'\xff\xd9') if path.suffix=='.jpg' else end[-8:-4]==b'IEND',path
    for key,value in read(out/'settings.json')['sha256'].items():
        assert hashlib.sha256((ROOT/key).read_bytes()).hexdigest()==value,key
    for key,value in read(out/'analysis.json').items():
        assert hashlib.sha256((ROOT/key).read_bytes()).hexdigest()==value,key
    metrics = read(out/'metrics.json')
    assert metrics['image_comparison']['views']==len(views)
    with np.load(out/'reference_check.npz') as ref:
        deltas=abs(ref['median'][ref['road']])
    print('Verified versions and all',len(views),'views, including',len(review['additional_instants']),'requested instants')
    print(len(deltas),'paved cells, absolute height residual (cm)',np.percentile(deltas,[50,90])*100)
    print('All',len(groups),'camera groups and sheets present')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('--road-run',required=True)
    parser.add_argument('--outlines-only',action='store_true')
    opts=parser.parse_args()
    out=ROOT/'eval/stage1'/opts.run
    review=read(ROOT/'layout/review/review.json')
    checks = [dict(g=g,cam=c) for g,c in review['regression_views']]
    checks += [dict(g=g,cam=c,drive='n24') for g,c in read(ROOT/'layout/review/n24_review.json')['regression_views']]
    contact(out,checks,False)
    if not opts.outlines_only:
        validate(out,out.parent/opts.road_run,review)
        contact(out,checks,True)
        additional(out,review['additional_instants'])
