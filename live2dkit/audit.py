"""File-graph inspection. This does not claim to render or load a MOC."""
from collections import Counter
import math
from pathlib import Path
import struct
import zlib

from .files import check_file, compare, digest, hashed_tree, new_dir, profile, read, reject, safe, write

BASE = {'ParamAngleX', 'ParamAngleY', 'ParamAngleZ', 'ParamEyeLOpen', 'ParamEyeROpen',
        'ParamEyeBallX', 'ParamEyeBallY', 'ParamMouthOpenY', 'ParamMouthForm',
        'ParamBodyAngleX', 'ParamBodyAngleY', 'ParamBodyAngleZ', 'ParamBreath'}


def unique(items, label):
    dup = [v for v, n in Counter(items).items() if n > 1]
    if dup:
        reject(f'duplicate {label}: {dup}')


def number(v):
    if type(v) not in (int, float) or not math.isfinite(v):
        reject(f'expected a finite number, got {v!r}')
    return v


def dimensions(path):
    with path.open('rb') as f:
        h = f.read(33)
    if (len(h) != 33 or h[:16] != b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR'
            or zlib.crc32(h[12:29]) != int.from_bytes(h[29:], 'big')):
        reject(f'bad PNG header: {path.name}')
    w, h = struct.unpack('>II', h[16:24])
    if min(w, h) == 0:
        reject('empty texture')
    return [w, h]


def inspect(model, strict=False, lock=None):
    model = check_file(model)
    if not model.name.endswith('.model3.json'):
        reject('expected *.model3.json')
    root = model.parent
    refs = read(model)['FileReferences']
    hashes = {model.name: digest(model)}
    warnings, errors = [], []

    def take(name):
        path = check_file(safe(root, name))
        if name not in hashes:
            hashes[name] = digest(path)
        return path

    def payload(name):
        return read(take(name))

    moc = take(refs['Moc'])
    with moc.open('rb') as f:
        if f.read(4) != b'MOC3' or moc.stat().st_size < 64:
            reject('invalid MOC3 header or truncated file')
    if not refs['Textures']:
        reject('empty texture list')
    unique(refs['Textures'], 'texture')
    sizes = [dimensions(take(n)) for n in refs['Textures']]
    for optional in ('Pose', 'UserData'):
        if refs.get(optional):
            payload(refs[optional])
    cdi = payload(refs['DisplayInfo']) if refs.get('DisplayInfo') else {}
    ids = [p['Id'] for p in cdi.get('Parameters', [])]
    unique(ids, 'parameter')
    declared = set(ids)
    if not ids:
        warnings.append('No CDI parameter inventory. Verify against the loaded Core.')
    used = set()
    for group in read(model).get('Groups', []):
        if group.get('Target') == 'Parameter':
            used.update(group['Ids'])
    exp = refs.get('Expressions', [])
    unique([e['Name'] for e in exp], 'expression name')
    unique([e['File'] for e in exp], 'expression file')
    for e in exp:
        data = payload(e['File'])
        pars = data['Parameters']
        unique([p['Id'] for p in pars], e['Name'])
        if not pars:
            errors.append(f'empty expression {e["Name"]}')
        for p in pars:
            pid = p['Id']
            used.add(pid)
            number(p['Value'])
            blend = p.get('Blend', 'Add')
            if blend not in {'Overwrite', 'Multiply', 'Add'}:
                errors.append(f'invalid blend {pid} in {e["Name"]}')
            if pid in {'ParamEyeLOpen', 'ParamEyeROpen'} and blend != 'Multiply':
                warnings.append(f'check blink composition: {e["Name"]} {pid} {blend}')
    motions = 0
    for group in refs.get('Motions', {}).values():
        for row in group:
            data = payload(row['File'])
            motions += 1
            if row.get('Sound'):
                take(row['Sound'])
            used.update(c['Id'] for c in data['Curves'] if c['Target'] == 'Parameter')
    physics = payload(refs['Physics']) if refs.get('Physics') else {}
    chains = physics.get('PhysicsSettings', [])
    unique([s['Id'] for s in chains], 'physics group')
    inputs, outputs = set(), []
    for chain in chains:
        for src in chain['Input']:
            inputs.add(src['Source']['Id'])
            if not 0 <= number(src['Weight']) <= 100:
                errors.append(f'input weight: {chain["Id"]}')
        for v in chain['Output']:
            pid = v['Destination']['Id']
            outputs.append(pid)
            j = v['VertexIndex']
            if type(j) is not int or not 1 <= j < len(chain['Vertices']):
                errors.append(f'invalid pendulum vertex {j} in {chain["Id"]}')
            if not 0 < number(v['Weight']) <= 100 or not number(v['Scale']):
                errors.append(f'ineffective physics output {pid}')
    if physics:
        meta = physics['Meta']
        for field, count in [('PhysicsSettingCount', len(chains)), ('TotalOutputCount', len(outputs)),
                             ('TotalInputCount', sum(len(g['Input']) for g in chains)),
                             ('VertexCount', sum(len(g['Vertices']) for g in chains))]:
            if field in meta and count != meta[field]:
                errors.append(f'physics counts disagree: {field}')
    used.update(inputs | set(outputs))
    vtname = model.name.removesuffix('.model3.json') + '.vtube.json'
    mapped, toggles = [], []
    if safe(root, vtname).exists():
        cfg = payload(vtname)
        paths = cfg.get('FileReferences', {})
        if paths.get('Model') and paths['Model'] != model.name:
            errors.append('tracking targets a different model')
        for field in ('Icon', 'IdleAnimation'):
            if paths.get(field):
                take(paths[field])
        for row in cfg['ParameterSettings']:
            pid = row['OutputLive2D']
            mapped.append(pid)
            if not row['Input']:
                errors.append('unnamed tracking input: ' + pid)
            for axis in ('Input','Output'):
                if number(row[axis+'RangeLower']) == number(row[axis+'RangeUpper']):
                    errors.append('empty tracking range: ' + pid)
        hotkeys = cfg.get('Hotkeys', [])
        unique([h['HotkeyID'] for h in hotkeys if h.get('HotkeyID')], 'hotkey id')
        for h in hotkeys:
            if h.get('Action') == 'ToggleExpression':
                target = h['File']
                take(target)
                toggles.append(target)
                if target not in {e['File'] for e in exp}:
                    errors.append('expression hotkey outside model: ' + target)
        clash = sorted(set(outputs) & set(mapped))
        if clash:
            errors.append(f'physics and tracking both write {clash}')
        used.update(mapped)
    if declared and (used - declared):
        errors.append(f'unknown parameter(s): {sorted(used - declared)}')
    if strict:
        if not all(s == [4096, 4096] for s in sizes):
            errors.append('expected 4096 square atlases')
        if set(toggles) != {e['File'] for e in exp}:
            errors.append('tracking hotkeys do not cover the expression files')
        if len(exp) < 17 or len(set(mapped)) < 18 or not outputs:
            errors.append('require 17 expressions, 18 mappings and physics for this delivery profile')
        if BASE - declared:
            errors.append(f'missing base controls: {sorted(BASE - declared)}')
    counts = dict(parameters=len(ids), drawables=len(cdi.get('Drawables', [])), expressions=len(exp),
                  physics_groups=len(chains), physics_outputs=len(outputs), tracking=len(mapped))
    delta = None
    if lock:
        delta = compare(lock['runtime'], hashed_tree(root))
        if delta['missing'] or delta['unexpected'] or delta['changed']:
            errors.append('directory differs from exact frozen reference. Inspect delta.')
        for key, got in counts.items():
            if got != lock['reference'][key]:
                errors.append(f'wrong {key}: {got}')
    return {'passed': not errors, 'scope': 'file graph and declared parameters only', 'model': model.name,
            'moc_sha256': hashes[refs['Moc']], 'textures': sizes, 'counts': counts,
            'motions': motions, 'delta': delta, 'warnings': warnings, 'errors': errors,
            'resources': hashes}


def audit(args):
    result = inspect(args.model, args.strict, profile(args.profile) if args.profile else None)
    if args.out:
        out = new_dir(args.out, args.model.parent)
        write(out / 'audit.json', result)
    result['resource_count'] = len(result.pop('resources'))
    return result
