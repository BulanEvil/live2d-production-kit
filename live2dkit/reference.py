"""Locked reproductions of two previously delivered characters using owner-held input files."""
import csv
import os
import runpy
import tempfile
from pathlib import Path
import shutil
import subprocess
import sys

from .files import ROOT, check_file, compare, digest, hashed_tree, new_dir, profile, read, reject, safe, write


def copy_inputs(source, lock, out):
    """Only copy the exact inputs, including scripts, that belong to the named revision."""
    source = Path(source).resolve(strict=True)
    src = source / 'Project' if (source / 'Project').is_dir() else source
    if src.resolve() != src:
        reject('Project must be a real directory')
    wanted = lock['inputs']
    files = {name: safe(src, name) for name in wanted}
    bad = [n for n, f in files.items() if not f.is_file() or digest(f) != wanted[n]]
    if bad:
        reject('input does not match ' + lock['profile'] + ': ' + ', '.join(bad))
    wd = new_dir(out, source)
    project = new_dir(wd / 'Project')
    for name, path in files.items():
        dst = safe(project, name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst)
        if digest(dst) != wanted[name]:
            reject(f'input changed during copy: {name}')
    write(wd / 'input-lock.json', {'profile': lock['profile'], 'inputs': wanted})
    return wd


def inputs(args):
    lock = profile(args.profile)
    wd = copy_inputs(args.source, lock, args.out)
    return {'folder': str(wd), 'verified_inputs': len(lock['inputs']), 'private': True}


def baseline(args):
    """Recreate only the known owner-provided driver, with the locked model's limits."""
    lock = profile(args.profile)
    src = args.source.resolve(strict=True)
    folder = src/'Project' if (src/'Project').is_dir() else src
    if folder.resolve()!=folder:
        reject('linked project root')
    base = ROOT/'profiles'/args.profile
    with (base/'parameters.csv').open(encoding='utf-8') as fp:
        limits = {p['parameter']:(float(p['min']),float(p['max'])) for p in csv.DictReader(fp)}
    with (base/'physics.csv').open(encoding='utf-8') as fp:
        outputs = {p['output'] for p in csv.DictReader(fp)}
    with tempfile.TemporaryDirectory(prefix='l2kit-drive-') as td:
        for name in ('stress_motion.py','stress_poses.json'):
            key = 'engine13/'+name
            target = shutil.copyfile(safe(folder,key),Path(td)/name)
            if digest(target)!=lock['inputs'][key]:
                reject('unexpected source for historical drive: '+key)
        module = runpy.run_path(str(Path(td)/'stress_motion.py'))
        frames,adaptation = module['fit'](module['sequence'](),limits,outputs)
        if len(frames)!=1681:
            reject('expected 1680 pressure frames plus closing sample')
        data = module['motion'](frames)
    out = new_dir(args.out,src)
    write(out/'stress.motion3.json',data)
    write(out/'drive.json',frames[:-1])
    info = dict(profile=args.profile,adaptation=adaptation,frames=len(frames)-1,warmup=120,
                drive_sha256=digest(out/'drive.json'))
    write(out/'baseline.json',info)
    return info


def rebuild(args):
    lock = profile(args.profile)
    who = lock['character']
    editor = check_file(args.editor)
    if not args.from_psd:
        node = check_file(args.node or shutil.which('node') or 'node')
        modules = Path(args.modules).resolve(strict=True) if args.modules else None
        if modules is None:
            reject('pass --modules pointing to the pinned node_modules, or use --from-psd')
        versions = {'sharp': '0.35.6', 'ag-psd': '34.2.6', 'pngjs': '7.0.0'}
        for name, version in versions.items():
            if read(modules / name / 'package.json')['version'] != version:
                reject(f'expected {name} {version}')
    run = copy_inputs(args.source, lock, args.out)
    src = run / 'Project'
    out = run / 'Candidate'
    env = os.environ.copy()
    for key in ('NODE_OPTIONS', 'PYTHONPATH', 'NODE_PATH', 'PYTHONHOME'):
        env.pop(key, None)
    env.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    generated = [f'{who}.psd', f'{who}.psd.json', f'AutoRig/{who}.psd',
                 f'AutoRig/{who}.psd.json', 'Reference-alpha.png']
    if not args.from_psd:
        # No inherited output can masquerade as a reconstruction.
        original = new_dir(run / 'InputPSD')
        for name in generated:
            dst = original / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            (src / name).rename(dst)
        env['NODE_PATH'] = str(modules)
        subprocess.run([node, lock['layer_script']], cwd=src, env=env, check=True)
    source_diff = compare({k: lock['inputs'][k] for k in generated},
                          {k: digest(check_file(src / k)) for k in generated})
    write(run / 'layers.json', source_diff)
    print(f'{who} layers: {source_diff}', file=sys.stderr, flush=True)
    subprocess.run([sys.executable, '-B', '-X', 'utf8', '-u', 'engine13/autorig.py',
                    '--psd', src / 'AutoRig' / (who + '.psd'), '--ref', src / 'Reference-alpha.png',
                    '--out', out, '--head-mode', 'spherical-xy', '--editor', editor],
                   cwd=src, env=env, check=True)
    rt = out / 'runtime_4k'
    delta = compare(lock['runtime'], hashed_tree(rt))
    gate = read(out / 'qa_gate/QA_gate_report.json')
    result = {'profile': args.profile, 'method': 'supplied PSD' if args.from_psd else 'recreated PSD',
              'inputs': len(lock['inputs']), 'layers': source_diff, 'runtime': delta,
              'mae': gate['diff_metrics']['global_mae'], 'psd_pass': gate['gate_passed'],
              'runtime_identical': not any(delta[k] for k in ('changed', 'missing', 'unexpected')),
              'editor_readback': 'pending', 'official_editor': 'untested', 'tracking': 'untested'}
    check_file(out / (who + '.psd2live'))
    write(run / 'reproduction.json', result)
    critical = [n for n in delta['changed'] if not n.endswith(('.can3', '.cmo3'))]
    if source_diff['changed'] or delta['unexpected'] or delta['missing'] or critical or not gate['gate_passed']:
        reject(f'expected inputs or runtime differ: {run / "reproduction.json"}')
    return result
