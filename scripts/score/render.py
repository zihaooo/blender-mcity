"""OptiX only. Save the site overview first, then padded S-iter images."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import bpy

sys.path[:0] = [str(Path(__file__).resolve().parents[2]/'src'), str(Path(__file__).resolve().parent)]
from mcity.blender.common import ROOT, cycles, set_view

from mcity.review import stem

scene = bpy.context.scene
cycles(scene)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument('run', nargs='?', default='cycles')
parser.add_argument('--overview-only',action='store_true')
parser.add_argument('--preview',action='store_true',help='Render selected S-iter views for review')
parser.add_argument('--sample', type=Path, default=ROOT/'work/review.json')
parser.add_argument('--resume',action='store_true',help='Only fill missing images after checking the version hashes')
parser.add_argument('--worker',type=int,default=0)
parser.add_argument('--workers',type=int,default=1)
parser.add_argument('--batch',action='store_true',help='Group stills by resolution for Cycles')
parser.add_argument('--samples',type=int,default=4)
parser.add_argument('--assembly-pass', action='store_true', help='Measure visible surfaces by parent ID')
opts = parser.parse_args(args)
out = ROOT/'eval/stage1'/opts.run
assert 0 <= opts.worker < opts.workers
if opts.batch and opts.resume:
    parser.error('Use a new run for grouped camera evaluation. --resume is for individual stills.')
if opts.worker == 0 and not opts.resume:
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(opts.sample, out/'s_iter.json')
sample = json.loads((out/'s_iter.json').read_text())
if len(sample) != len({stem(v) for v in sample}):
    raise ValueError('Duplicate render filenames')
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.compression = 25
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_percentage = 100
scene.render.use_border = False
scene.render.use_persistent_data = True
scene.cycles.samples = opts.samples
scene.cycles.use_auto_tile = False
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2
scene.cycles.use_adaptive_sampling = False
scene.camera = bpy.data.objects['site_overview']
scene.render.resolution_x, scene.render.resolution_y = 1600, 2400
if opts.assembly_pass:
    from assembly_pass import configure
    from mcity.blender.common import hide_marked
    hidden = hide_marked(scene)
    names = configure(scene)
    if opts.worker == 0 and not opts.resume:
        (out/'assemblies.json').write_text(json.dumps(names, indent=2))
sources = [*ROOT.glob('scripts/**/*.py'), *ROOT.glob('src/mcity/**/*.py'), *ROOT.glob('layout/**/*.json'),
           *ROOT.glob('components/**/*.py'), *ROOT.glob('components/**/*.json'), Path(bpy.data.filepath)]
settings = dict(blender=bpy.app.version_string, engine='CYCLES', backend='OPTIX',
                samples=scene.cycles.samples, workers=opts.workers, max_bounces=scene.cycles.max_bounces,
                compression=scene.render.image_settings.compression, assembly_pass=opts.assembly_pass, adaptive=False, transform=scene.view_settings.view_transform,
                world=scene.world.name, denoising=False,
                sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sources})
if opts.batch:
    settings['batch'] = True
if opts.assembly_pass:
    settings['hidden'] = hidden
if opts.worker == 0 and not opts.resume:
    (out/'settings.json').write_text(json.dumps(settings, indent=2))
else:
    master = json.loads((out/'settings.json').read_text())
    if settings != master:
        raise RuntimeError('Render workers must use the same scene and settings')


def save(name):
    scene.render.filepath = str(out/name)
    if opts.resume and (out/name).exists():
        with (out/name).open('rb') as stream:
            stream.seek(-8, 2)
            if stream.read(4)==b'IEND':
                return
    if bpy.ops.render.render(write_still=True) != {'FINISHED'}:
        raise RuntimeError(f'Failed to render {name}')


if opts.worker == 0:
    save('overview.png')
if not opts.overview_only:
    if opts.preview:
        sample = [min((s for s in sample if s['cam']==c and s.get("drive","fns")=="fns"),key=lambda s:abs(s['g']-g))
                  for g,c in [(2935,0),(2935,2),(2935,5),(2973,2),(2973,5),(3955,1),(1806,5),(1781,0),(3189,5),(2183,0),(4629,5)]]
    if opts.worker==0:
        (out/'rendered.json').write_text(json.dumps(sample))
    views = sample[opts.worker::opts.workers]
    if opts.batch:
        # Group stills by pinhole grid. Key only the evaluation camera in
        # memory, never the saved model. There is no motion blur or subframe
        # sampling. At each integer frame verify the exact SfM transform.
        import numpy as np
        scene.render.use_motion_blur = False
        cam = bpy.data.objects['drive']
        cam.rotation_mode = 'QUATERNION'
        for w,h in sorted({tuple(v['pinhole'][:2]) for v in views}):
            group = [v for v in views if v['pinhole'][:2]==[w,h]]
            cam.animation_data_clear()
            cam.data.animation_data_clear()
            for i,v in enumerate(group,1):
                set_view(scene, cam, v)
                cam.keyframe_insert(data_path='location',frame=i)
                cam.keyframe_insert(data_path='rotation_quaternion',frame=i)
                cam.data.keyframe_insert(data_path='lens',frame=i)
            scene.frame_start,scene.frame_end = 1,len(group)
            for i,v in enumerate(group,1):
                scene.frame_set(i)
                expected = np.array(v['pose']) @ np.diag([1,-1,-1,1])
                assert np.allclose(cam.matrix_world,expected,rtol=0,atol=2e-5)
                assert abs(cam.data.lens*w/cam.data.sensor_width-v['pinhole'][2])<.001
            def written(s):
                view = group[s.frame_current-1]
                name = stem(view)+'.png'
                Path(s.render.frame_path(frame=s.frame_current)).replace(out/name)
            scene.render.filepath = str(out/f"batch{opts.worker}_####")
            bpy.app.handlers.render_write.append(written)
            try:
                if bpy.ops.render.render(animation=True) != {'FINISHED'}:
                    raise RuntimeError('Failed to render camera group')
            finally:
                bpy.app.handlers.render_write.remove(written)
    else:
        for v in views:
            set_view(scene, bpy.data.objects['drive'], v)
            save(stem(v)+'.png')
