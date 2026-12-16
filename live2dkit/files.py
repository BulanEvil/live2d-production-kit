"""Strict, non-destructive file handling shared by all commands."""
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ('alan-r19', 'bocchi-rc4e')


def reject(message):
    raise ValueError(message)


def distinct(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            reject(f'duplicate JSON field: {k}')
        obj[k] = v
    return obj


def finite(s):
    v = float(s)
    if not math.isfinite(v):
        reject('non-finite JSON number')
    return v


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                      object_pairs_hook=distinct, parse_constant=reject, parse_float=finite)


def write(path, obj):
    with Path(path).open('x', encoding='utf-8', newline='\n') as fp:
        json.dump(obj, fp, indent=2, ensure_ascii=False, allow_nan=False)
        fp.write('\n')


def digest(path):
    with Path(path).open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def safe(root, name):
    """Resolve plain POSIX bundle paths. Reject browser escapes and linked paths."""
    if (not isinstance(name, str) or re.search(r'[:?#%\\\x00-\x1f]', name) or
            any(not part or part in ('.', '..') or part.endswith(('.', ' '))
                for part in name.split('/'))):
        reject(f'unsafe relative path: {name!r}')
    root = Path(root).resolve(strict=True)
    path = root / name
    if path.resolve() != path or not path.resolve().is_relative_to(root):
        reject(f'linked or escaped resource: {name!r}')
    return path


def check_file(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        reject(f'missing or empty file: {p}')
    return p.resolve()


def new_dir(path, *protect):
    out = Path(path).resolve()
    for p in protect:
        if out.is_relative_to(Path(p).resolve()):
            reject(f'choose a fresh directory outside {p}')
    out.mkdir(parents=True, exist_ok=False)
    return out


def profile(name):
    if name not in PROFILES:
        reject('unknown reference profile')
    return read(ROOT / 'profiles' / name / 'lock.json')


def hashed_tree(root):
    root = Path(root).resolve(strict=True)
    return {p.relative_to(root).as_posix(): digest(safe(root, p.relative_to(root).as_posix()))
            for p in sorted(root.rglob('*')) if p.is_file()}


def compare(expected, actual):
    return {'missing': sorted(expected.keys() - actual.keys()),
            'unexpected': sorted(actual.keys() - expected.keys()),
            'changed': sorted(k for k in actual.keys() & expected.keys() if actual[k] != expected[k]),
            'matched': sum(actual.get(k) == v for k, v in expected.items())}
