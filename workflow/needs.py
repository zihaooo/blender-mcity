"""What a script depends on: the project modules it imports, directly or through others, and the layout files they name."""
import ast
from functools import lru_cache
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ROOT/'src', ROOT


def module(name, beside):
    """File of a project module, or None for a library. Scripts also import their neighbours."""
    for folder in (beside, *FOLDERS):
        path = folder.joinpath(*name.split('.'))
        for file in (path.with_suffix('.py'), path/'__init__.py'):
            if file.is_file():
                return file
    return None


@lru_cache(None)
def imports(file):
    names = set()
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ''
            if node.level:          # from . import x: the package of this file, or one above
                package = file.parent
                for _ in range(node.level-1):
                    package = package.parent
                root = next(f for f in FOLDERS if package.is_relative_to(f))
                base = '.'.join([*package.relative_to(root).parts, *([base] if base else [])])
            names |= {base, *(f'{base}.{a.name}' for a in node.names)}
    parents = {'.'.join(n.split('.')[:i]) for n in names for i in range(1, n.count('.')+2)}
    return {f for n in parents if n for f in [module(n, file.parent)] if f}


def code(*scripts):
    """The scripts and every project module they reach."""
    found, waiting = set(), [ROOT/s for s in scripts]
    while waiting:
        file = waiting.pop()
        if file not in found:
            found.add(file)
            waiting += imports(file)
    return sorted(str(f.relative_to(ROOT)) for f in found)


def layout(*scripts):
    """Layout files that this code names, whatever way it puts the path together: tables and pictures."""
    text = '\n'.join((ROOT/f).read_text() for f in code(*scripts))
    named = set(re.findall(r"([a-z0-9_]+)\.(?:json|png|jpg)", text)) | set(re.findall(r"'([a-z0-9_]+)'", text))
    return sorted(str(f.relative_to(ROOT)) for f in (ROOT/'layout').rglob('*.*')
                  if f.suffix in ('.json', '.png', '.jpg') and f.stem in named and f.parent.name not in ('limbs', 'review', 'rulers'))


if __name__ == '__main__':
    import sys
    print('\n'.join(code(*sys.argv[1:])+layout(*sys.argv[1:])))
