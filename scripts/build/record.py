"""Keep what a scene was built from: scene/sources/VERSION.tgz with code, layout and derived inputs, and VERSION.json with
their checksums, the checksum of the scene and the Git commit. Takes the write permission off the scene and its libraries.

python3 scripts/build/record.py scene/mcity_stage1_v23.blend
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
CODE = 'AGENTS.md', 'pyproject.toml', 'uv.lock', 'components', 'layout', 'scripts', 'src', 'workflow'
DERIVED = 'work/site.npz', 'work/foundations.npy', 'work/feet.npy', 'work/lawn.npz', 'work/road_details.npz', 'work/covers.json'
KINDS = '.py', '.md', '.json', '.csv', '.toml', '.lock', '.yaml', '.html', '.png', '.jpg', ''


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*command):
    return subprocess.run(['git', *command], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('scene', type=Path)
    scene = ap.parse_args().scene.resolve()
    files = [f for name in CODE for f in ([ROOT/name] if (ROOT/name).is_file() else sorted((ROOT/name).rglob('*')))
             if f.is_file() and f.suffix in KINDS and '__pycache__' not in f.parts and not any(p.startswith('.') for p in f.relative_to(ROOT).parts)]
    files += [ROOT/f for f in DERIVED]
    folder = scene.parent/'sources'
    folder.mkdir(exist_ok=True)
    archive = folder/f'{scene.stem}.tgz'
    if archive.exists():
        raise SystemExit(f'{archive} exists already. A version is built once.')
    shelf = scene.parent/'library'
    libraries = sorted(shelf.rglob('*.blend'))
    with tarfile.open(archive, 'w:gz') as pack:
        for f in files:
            pack.add(f.resolve(), f.relative_to(ROOT))
    changed = git('status', '--porcelain').splitlines()
    about = dict(scene=scene.name, sha256=digest(scene), git_commit=git('rev-parse', 'HEAD'), uncommitted_files=len(changed),
                 libraries={str(f.relative_to(shelf)): digest(f) for f in libraries}, files={str(f.relative_to(ROOT)): digest(f) for f in files})
    archive.with_suffix('.json').write_text(json.dumps(about, indent=1)+'\n')
    for f in (scene, archive, *libraries):
        f.chmod(f.stat().st_mode & ~0o222)
    print(f'{len(files)} files kept in {archive.name}')


main()
