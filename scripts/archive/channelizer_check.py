"""Compare orange regions of cone and drum crops on the original camera grid."""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from mcity.camera import project, view_camera
from mcity.review import stem


# Manual measurements on the original 1920 by 1200 images. Each row gives
# top centre x, top y, base left and right x and lowest visible base y.
LANDMARKS = [
    ('cone_012','g05217_cam0',[1521,761,1484,1549,900]),
    ('cone_006','g05394_cam2',[1259.5,785,1203,1304,944]),
    ('cone_009','g01930_cam3',[1476,935,1434,1508,1068]),
    ('drum_016','g02551_cam2',[344.5,670,296,406,799]),
    ('cone_007','g01962_cam3',[1528,937,1479,1568,1066]),
    ('drum_002','g02432_cam2',[846,712,775,918,886]),
]


def outlines(out,versions,vertices):
    views = {stem(v):v for v in json.loads((out/'sample.json').read_text())}
    with (out/'windows.csv').open() as file:
        boxes = {(r['assembly'],r['stem']):r for r in csv.DictReader(file)}
    columns = ('top_center_x','top_y','base_left_x','base_right_x','base_bottom_y')
    sheets,rows = [],[]
    for name,key,photo in LANDMARKS:
        if (name,key) not in boxes:
            continue
        box = boxes[name,key]
        v = views[key]
        parts = ('shell','foot') if name.startswith('cone') else ('grip','tyre')
        im = cv2.imread(str(out/'crops'/f"{name}_{box['index']}_drive.jpg"))
        # Use identical photo pixels for both panels, with the mesh edges
        # in each camera's original distorted coordinate system.
        origin = np.array([int(box['x']),int(box['y'])])
        panels,measurements = [],[]
        for i,color in enumerate(((255,50,210),(220,255,0))):
            panel = cv2.resize(im,None,fx=2,fy=2)
            for label in parts:
                xyz = vertices[f'{i}_{name}_{label}']
                uv,d = project(xyz,np.asarray(v['pose']),v['cam'],view_camera(v))
                assert d.min()>0
                hull = cv2.convexHull(np.rint((uv-origin+.5)*2).astype('i'))
                cv2.polylines(panel,[hull],True,color,2,cv2.LINE_AA)
                if label==parts[0]:
                    top = uv[xyz[:,2]>xyz[:,2].max()-.004]
                    x = (top[:,0].min()+top[:,0].max())/2
                    y = top[:,1].min()
                else:
                    measurements.append([x,y,uv[:,0].min(),uv[:,0].max(),uv[:,1].max()])
            tile = cv2.resize(panel,(400,400),interpolation=cv2.INTER_AREA)
            tile = cv2.copyMakeBorder(tile,28,0,0,0,cv2.BORDER_CONSTANT,value=(32,32,32))
            cv2.putText(tile,f'{name}   {key}    {versions[i]}',(8,19),0,.5,color,1,cv2.LINE_AA)
            panels.append(tile)
        sheets.append(np.hstack(panels))
        for label,true,a,b in zip(columns,photo,*measurements):
            rows.append([name,key,label,true,round(a,2),round(b,2)])
        print(name,'mean absolute coordinate error in px',
              np.mean(abs(np.asarray(measurements)-photo),axis=1).round(2))
    if not sheets:
        return
    cv2.imwrite(str(out/'outlines.jpg'),np.vstack(sheets),[cv2.IMWRITE_JPEG_QUALITY,96])
    with (out/'outlines.csv').open('w',newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['assembly','camera','landmark_px','photo',*versions])
        writer.writerows(rows)


def orange(image):
    # Use hue and saturation to ignore changes in overall brightness.
    # White collars are gaps in the mask. The tyre is assessed separately by eye.
    hue,sat,val = cv2.split(cv2.cvtColor(image,cv2.COLOR_BGR2HSV))
    return ((hue<20)|(hue>170)) & (sat>98) & (val>49)


def compare(out,versions):
    scores = []
    with (out/'windows.csv').open() as f:
        for row in csv.DictReader(f):
            name = row['assembly']
            if not name.startswith(('cone_','drum_')):
                continue
            prefix = name+'_'+row['index']+'_'
            photo,old,new = [orange(cv2.imread(str(out/'crops'/(prefix+tag+'.jpg'))))
                             for tag in ('drive',*versions)]
            # Each score describes the entire fixed camera window, including
            # neighbouring objects in the mixed groups. Do not align the crops.
            values = [np.count_nonzero(photo & render)/max(1,np.count_nonzero(photo | render))
                      for render in (old,new)]
            scores.append([name,row['stem'],*[round(x,4) for x in values]])
    with (out/'orange.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['assembly','view',*[v+'_iou' for v in versions]])
        writer.writerows(scores)
    for kind in ('cone','drum'):
        subset = [row for row in scores if row[0].startswith(kind)]
        if subset:
            values = np.array([row[2:] for row in subset])
            print(kind,len(values),'windows, median overlap',np.median(values,axis=0))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--vertices',type=Path,help='Pair of scenes exported by channelizer_vertices.py')
    parser.add_argument('--versions',nargs=2,default=['v14','v15'])
    args = parser.parse_args()
    compare(args.output,args.versions)
    if args.vertices:
        with np.load(args.vertices) as vertices:
            outlines(args.output,args.versions,vertices)
