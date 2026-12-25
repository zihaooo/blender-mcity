"""Score a saved Stage 1 scene: every measurement, then the 13 rows and their average.

.venv/bin/python scripts/score/evaluate_stage1.py --scene scene/mcity_stage1_v20.blend --version v20 \\
    --output eval/stage1/evaluation_v20

Renders the passes, measures lines, objects, colours and completeness, and writes the
scorecard. Two inputs are read by eye and belong to one scene:
  materials/class_labels.csv  n, kind: what the photograph shows at the ring of each blind crop
                              in materials/class_sheet_*.jpg. The kinds are in material_check.py.
  object_review.csv           unit, verdict, why: objects reported off whose match is false or unclear.
Two more may stand beside the first: class_review.csv (n, kind; second looks) and
colour_review.csv (material, on_object; "no" where the colour patches miss their object).
Without the labels the run stops after the measurements and says what to read. Give the
files with --readings and --object-review and run again: finished steps are kept, as long
as the scene is the same file. The blind crops are drawn before anything is scored, and
the key that names the modelled material is never needed to read them.

The renders run side by side when the machine has enough free memory, else one after the
other; the pictures are the same. The blind crops are drawn before lines and objects are
measured, so they can be read meanwhile. The leaf colours come last, after the scorecard,
because no score needs them. Python steps use --jobs processes at most.

A table of brightness against the July photographs stands below the scorecard. It is for
information and enters no score. It compares at the same pixels where there are stills of the
scene from the sample cameras: --stills, by default eval/stage1/photo_render_VERSION/raw.
"""
import argparse
import atexit
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIGN_TINT = ('1.28', '.845')   # asphalt measured against white signs, the second neutral reference
# The steps start their own processes; more threads in each only slow the machine down.
ONE_THREAD = {**os.environ, **{f'{k}_NUM_THREADS': '1' for k in ('OPENBLAS', 'OMP', 'MKL')}}
SIDE_BY_SIDE = 70   # GB of free memory for the four renders and the export of all triangles, which alone takes about 30
HEAVY = {'triangles': 40, 'distance': 40}   # GB that must be free before these start beside renders
OPTIONAL = 'sun pass, brightness', 'brightness', 'brightness, stills'   # they enter no score: if one fails, the run goes on without it
READ = ('class_labels.csv', 'class_review.csv', 'colour_review.csv')


def free_memory():
    """GB that programs can still take."""
    return next(int(line.split()[1]) for line in open('/proc/meminfo') if line.startswith('MemAvailable'))/2**20


class Runner:
    """Runs each step once and keeps its time. A step counts as done when it finished before."""

    def __init__(self, opts, scene_hash):
        self.opts, self.file = opts, opts.output/'run.json'
        self.log = json.loads(self.file.read_text()) if self.file.exists() else dict(scene=str(opts.scene), sha256=scene_hash, seconds={})
        if self.log['sha256'] != scene_hash:
            sys.exit(f'{self.file} belongs to another scene file. Use a new --output.')
        self.lock, self.running, self.stopped = threading.Lock(), set(), False

    def __call__(self, name, command, *made, again=False):
        if name in self.log['seconds'] and not again and all(p.exists() for p in made):
            print(f'kept     {name}', flush=True)
            return
        for p in made:   # left over from a step that broke off
            if p.is_dir():
                shutil.rmtree(p)
        print(f'running  {name}', flush=True)
        start = time.time()
        # Scores of two scenes compare only if the same scripts measured both.
        script = next(Path(c) for c in command if str(c).endswith('.py'))
        digest = hashlib.sha256(script.read_bytes()+(HERE/'surface_points.py').read_bytes()).hexdigest()[:16]
        logs = self.opts.output/'logs'
        logs.mkdir(exist_ok=True)
        path = logs/(name.replace(' ', '_')+'.txt')
        while free_memory() < HEAVY.get(name, 0) and self.running and not self.stopped:
            time.sleep(2)   # a render of this run will end and free its memory
        with path.open('w') as out:
            with self.lock:
                if self.stopped:
                    sys.exit(f'{name} not started')
                process = subprocess.Popen([str(c) for c in command], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, env=ONE_THREAD)
                self.running.add(process)
            try:
                code = process.wait()
            finally:
                process.kill()   # does nothing to a finished process
                self.running.discard(process)
        text = path.read_text(errors='replace')
        # Blender leaves with code 0 even when its script fails.
        if code or 'Traceback (most recent call last)' in text or not all(p.exists() for p in made):
            if name in OPTIONAL and not self.stopped:
                print(f'WARNING  {name} failed, see {path}. The scores do not need it; the brightness table is missing or incomplete.', flush=True)
                return
            sys.exit(f'{name} failed, see {path}\n'+text[-1500:])
        script = next(Path(c) for c in command if str(c).endswith('.py'))
        with self.lock:
            self.log['seconds'][name] = round(time.time()-start)
            self.log.setdefault('scripts', {})[name] = [script.name, digest]
            self.file.write_text(json.dumps(self.log, indent=1)+'\n')
        print(f'done     {name}, {self.log["seconds"][name]} s', flush=True)

    def together(self, *chains):
        """Runs chains of steps side by side, the steps of a chain in order. If one fails, the others stop too."""
        with ThreadPoolExecutor(len(chains)) as pool:
            jobs = [pool.submit(lambda chain: [self(*step) for step in chain], chain) for chain in chains]
            try:
                for job in as_completed(jobs):
                    job.result()
            except BaseException:
                with self.lock:
                    self.stopped = True
                    for process in self.running:
                        process.terminate()
                raise


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--scene', type=Path, required=True)
    ap.add_argument('--version', required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--readings', type=Path, help='Folder with class_labels.csv, class_review.csv and colour_review.csv for this scene')
    ap.add_argument('--object-review', type=Path, help='Objects of this scene whose match is false or unclear')
    ap.add_argument('--sample', type=Path, default=ROOT/'work/review.json')
    ap.add_argument('--reference', type=Path, default=ROOT/'layout/rulers/edge_reference.json', help='True ground edges')
    ap.add_argument('--renamed', type=Path, default=ROOT/'layout/rulers/edge_reference_final.json', help='Ground edges named and read from the photographs; they give the score')
    ap.add_argument('--blind', type=Path, default=ROOT/'eval/stage1/edges_blind/reference.json',
                    help='Second set of true ground edges, drawn without a scene')
    ap.add_argument('--no-blind', action='store_true', help='Leave the blind points out: every look makes them less independent')
    ap.add_argument('--leaves', action='store_true', help='Also measure leaf colour per plant. Renders the July views with light, about half an hour')
    ap.add_argument('--evidence', type=Path, default=ROOT/'eval/stage1/completeness/evidence.npz')
    ap.add_argument('--stills', type=Path, help='Folder with stills of this scene from the sample cameras, for the brightness table')
    ap.add_argument('--seed', type=int, default=5, help='Seed of the blind crops; use another one for each version')
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--one-by-one', action='store_true', help='Never run the renders side by side, for a machine that others need')
    ap.add_argument('--blender', type=Path, default=Path('/opt/blender-5.3.0-linux-x64/blender'))
    opts = ap.parse_args()
    for name in ('scene', 'output', 'sample', 'reference', 'renamed', 'blind', 'evidence'):
        setattr(opts, name, getattr(opts, name).resolve())
    if not opts.scene.exists():
        ap.error(f'{opts.scene} does not exist')
    begun = time.time()
    out, passes, mat = opts.output, opts.output/'passes', opts.output/'materials'
    small = passes/'materials'
    out.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(opts.scene.read_bytes()).hexdigest()
    step = Runner(opts, digest)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit('stopped'))   # so that the running steps and a copied scene go too
    if ROOT not in opts.scene.parents:   # the render scripts name their inputs relative to the project
        inside = ROOT/f'eval/stage1/.{opts.version}_{digest[:8]}'
        shutil.rmtree(inside, ignore_errors=True)   # left by a run that was killed
        atexit.register(shutil.rmtree, inside, ignore_errors=True)
        inside.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(opts.scene, inside/opts.scene.name)
        if (opts.scene.parent/'library').is_dir():   # the plants are linked from there
            (inside/'library').symlink_to((opts.scene.parent/'library').resolve())
        opts.scene = inside/opts.scene.name

    def blender(script, *args):
        return [opts.blender, '-b', opts.scene, '--python-exit-code', '1', '--python', HERE/script, '--', *args]

    def python(script, *args):
        return [sys.executable, HERE/script, *args]

    # The material checks use every second instant of the original July sample.
    views = json.loads(opts.sample.read_text())
    instants = list(dict.fromkeys(v['g'] for v in views if v.get('drive', 'fns') == 'fns'))[:123:2]
    part = [v for v in views if v.get('drive', 'fns') == 'fns' and v['g'] in set(instants)]
    (out/'sample_materials.json').write_text(json.dumps(part))
    # The brightness table uses every July view. The sun pass of the others goes to a folder of its own.
    rest = [v for v in views if v.get('drive', 'fns') == 'fns' and v['g'] not in set(instants)]
    (out/'sample_brightness.json').write_text(json.dumps(rest))

    passes.mkdir(exist_ok=True)
    renders = [
        [('material pass', blender('material_pass.py', '--kind', 'material', '--sample', opts.sample, '--output', passes/'material'), passes/'material')],
        [('normal pass', blender('material_pass.py', '--kind', 'normal', '--sample', opts.sample, '--output', passes/'normal'), passes/'normal')],
        [('assembly pass', blender('render.py', passes/'asm', '--sample', opts.sample, '--assembly-pass', '--samples', '1', '--batch'), passes/'asm')],
        [('sun pass', blender('material_pass.py', '--kind', 'sun', '--sample', out/'sample_materials.json', '--output', small/'sun'), small/'sun'),
         ('sun pass, brightness', blender('material_pass.py', '--kind', 'sun', '--sample', out/'sample_brightness.json', '--output', passes/'sun_rest'), passes/'sun_rest'),
         ('triangles', blender('scene_triangles.py', '--output', passes/'scene.npz'), passes/'scene.npz'),
         ('distance', blender('completeness_distance.py', '--evidence', opts.evidence, '--output', passes/'distance.npz'), passes/'distance.npz')]]
    memory = free_memory()
    if opts.one_by_one or memory < SIDE_BY_SIDE:
        print(f'Renders one after the other: {"as asked" if opts.one_by_one else f"{memory:.0f} GB free, {SIDE_BY_SIDE} needed"}', flush=True)
        for chain in renders:
            for args in chain:
                step(*args)
    else:
        step.together(*renders)

    # The same renders, limited to the views of the material checks.
    for name, table in (('material', 'materials.json'), ('asm', 'assemblies.json')):
        (small/name).mkdir(exist_ok=True)
        (small/name/'rendered.json').write_text(json.dumps(part))
        for file in [table, *(p.name for p in (small/'sun').glob('*.png'))]:
            if not (small/name/file).exists():
                (small/name/file).symlink_to(passes/name/file)

    check = ['--passes', small, '--triangles', passes/'scene.npz', '--jobs', opts.jobs]
    old = opts.readings/'class_key.json' if opts.readings else None
    if old and old.exists() and (opts.readings/'class_labels.csv').exists():
        step('earlier crops', python('material_check.py', 'relook', *check, '--output', mat, '--known', old), mat/'class_key.json')
    else:
        step('blind crops', python('material_check.py', 'draw', *check, '--output', mat, '--seed', opts.seed), mat/'class_key.json')
    if not (mat/'class_labels.csv').exists() and not opts.readings:
        print(f'Ready to read: {mat}/class_sheet_*.jpg', flush=True)

    lines, edges, objects = out/'positions/lines_both.npz', out/'positions/edges_fine.npz', out/'positions/objects.csv'
    step('lines', python('position_lines.py', '--passes', passes, '--triangles', passes/'scene.npz', '--output', out/'positions', '--jobs', opts.jobs), lines, edges)
    step('objects', python('position_objects.py', '--passes', passes, '--triangles', passes/'scene.npz', '--output', out/'positions', '--jobs', opts.jobs), objects)
    step('completeness', python('completeness.py', 'score', '--evidence', opts.evidence, '--distance', passes/'distance.npz',
                                '--version', opts.version, '--output', out/'completeness.json'), out/'completeness.json')

    stills = opts.stills or ROOT/f'eval/stage1/photo_render_{opts.version}/raw'
    bright = out/'brightness/brightness.csv'
    found = ['--renders', stills] if stills.is_dir() else []
    step('brightness, stills' if found else 'brightness',   # stills that come later are used in the next run
         python('brightness.py', '--passes', passes, '--normal', passes/'normal', '--sun', small/'sun', passes/'sun_rest', *found,
                '--output', bright.parent, '--jobs', opts.jobs), bright)

    for name in READ if opts.readings else ():
        if (opts.readings/name).exists() and (opts.readings/name).resolve() != (mat/name).resolve():
            shutil.copyfile(opts.readings/name, mat/name)
    # The colour check always writes the same file names, so the second reference gets its own folder.
    other = mat/'sign_reference'
    other.mkdir(exist_ok=True)
    if (mat/'colour_review.csv').exists():
        shutil.copyfile(mat/'colour_review.csv', other/'colour_review.csv')
    step('colour', python('material_check.py', 'colour', *check, '--output', mat), mat/'colour.csv', again=True)
    step('colour, signs', python('material_check.py', 'colour', *check, '--output', other, '--asphalt-tint', *SIGN_TINT), other/'colour.csv', again=True)
    shutil.copyfile(other/'colour.csv', mat/'colour_sign_reference.csv')
    shutil.copyfile(other/'colour_summary.json', mat/'colour_summary_sign_reference.json')

    if (mat/'class_labels.csv').exists():
        step('surface kind', python('material_check.py', 'score', *check, '--output', mat), mat/'class_results.csv', again=True)
    command = python('stage1_score.py', '--lines', lines, '--edges', edges, '--objects', objects, '--reference', opts.reference, '--materials', mat,
                     '--completeness', out/'completeness.json', '--evidence', opts.evidence, '--triangles', passes/'scene.npz',
                     '--version', opts.version, '--output', out/'scorecard',
                     '--pass-settings', *(p/'settings.json' for p in (passes/'material', passes/'normal', passes/'asm', small/'sun')))
    if bright.exists():
        command += ['--brightness', bright]
    if opts.renamed.exists():
        command += ['--renamed', opts.renamed]
    if opts.blind.exists() and not opts.no_blind:
        command += ['--blind', opts.blind]
    if opts.object_review:
        command += ['--review', opts.object_review]
    code = subprocess.run([str(c) for c in command], cwd=ROOT).returncode
    labelled = (mat/'class_labels.csv').exists()
    print(f'Minutes: {(time.time()-begun)/60:.1f} for this run; seconds of every step: {step.log["seconds"]}')
    if not labelled:
        print(f'\nTo do: read {mat}/class_sheet_*.jpg and write class_labels.csv (n, kind) for the surface kind.')
    if not opts.object_review:
        print(f'To do: look at the objects in {out}/scorecard/position_worst.csv and list false matches for --object-review.')
    if opts.leaves and not code and not labelled:
        print('The leaf colours are measured after the scorecard, in the run that has the labels.')
    elif opts.leaves and not code:
        print('The scorecard is written. The leaf colours follow; they add lines of their own and change no score.', flush=True)
        leaves = mat/'leaf_colour_summary.json'
        step('leaf pass', blender('leaf_pass.py', '--sample', out/'sample_materials.json', '--output', small/'lit'), small/'lit/rendered.json')
        step('leaf colour', python('leaf_colour.py', '--passes', small, '--lit', small/'lit', '--tints', mat/'colour_summary.json', mat/'colour_summary_sign_reference.json',
                                   '--output', mat/'leaf_colour.csv', '--jobs', opts.jobs), leaves, again=True)
        code = subprocess.run([str(c) for c in [*command, '--leaves', leaves]], cwd=ROOT).returncode
    if not code and labelled and opts.object_review:
        print(f'All parts are scored. {passes} (about 3 GB) can be deleted.')
    sys.exit(code)


if __name__ == '__main__':
    main()
