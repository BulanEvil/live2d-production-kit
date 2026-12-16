"""Export an editable production starting point. The character's artwork determines the final sculpt."""
import csv
import json
from .audit import inspect
from .controls import prepare, facial, pendulums
from .editor import Editor
from .files import ROOT, check_file, digest, new_dir, read, reject, safe, write
from .geometry import validate
from .layers import inventory
from .warp import spatial


def expressions(root, spec):
    main = next(root.glob('*.model3.json'))
    data = read(main)
    refs = data['FileReferences']
    cfg = read(ROOT/'templates'/'expressions.json')
    allowed = {p['Id'] for p in read(safe(root,refs['DisplayInfo']))['Parameters']}
    out = []
    for i, (label, values) in enumerate(spec.get('expressions', cfg).items()):
        items = []
        for pid,v in values.items():
            key = 'Param'+pid
            if key not in allowed:
                reject(f'unknown control {key} in {label}')
            blend = 'Multiply' if pid in ('EyeLOpen','EyeROpen') else 'Add'
            items.append(dict(Id=key,Value=v,Blend=blend))
        filename = f'{spec["id"]}.mood{i:02}.exp3.json'
        write(root/filename, {'Type':'Live2D Expression','FadeInTime':.27,'FadeOutTime':.31,'Parameters':items})
        out.append({'Name':label,'File':filename})
    refs['Expressions'] = out
    main.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    with (ROOT/'templates'/'tracking.csv').open(encoding='utf-8') as fp:
        params = []
        for row in csv.DictReader(fp):
            inp, pid = row['Input'], row['OutputLive2D']
            if pid not in allowed:
                reject(f'unknown tracking parameter {pid}')
            params.append(dict(Folder='',Name=inp+'->'+pid,Input=inp,OutputLive2D=pid,
                               ClampInput=True,ClampOutput=True,UseBlinking=False,UseBreathing=False,
                               Smoothing=int(row['Smoothing']),Minimized=False,
                               **{k:float(v) for k,v in row.items() if 'Range' in k}))
    write(root/(spec['id']+'.vtube.json'),dict(Version=1,Name=spec['id'],ModelID=digest(main)[:32],
          FileReferences=dict(Icon='',Model=main.name,IdleAnimation=''),
          PhysicsSettings=dict(Use=True,UseLegacyPhysics=False,Live2DPhysicsFPS=60,PhysicsStrength=50,WindStrength=0),
          ParameterSettings=params,Hotkeys=[dict(HotkeyID=f'pose_{i}',Name=r['Name'],File=r['File'],
          Action='ToggleExpression',AutoReset=False) for i,r in enumerate(out)]))
    return main


def rig(args):
    spec = validate(read(args.spec))
    psd = check_file(args.psd)
    if psd.stem != spec['id']:
        reject('PSD stem must equal character id')
    doc, meta, names = inventory(psd)
    if list(doc.size) != spec['canvas']:
        reject('calibration and binding PSD are on different canvases')
    expected = {'face','mouth','lip_closed','nose','neck','topwear','front hair','back hair'}
    expected.update(a+'-'+s for a in ('eyewhite','irides','smile_lash','eyelash','eyebrow') for s in 'lr')
    if expected-set(names):
        reject(f'missing semantic layers: {expected-set(names)}')
    out = new_dir(args.out, psd.parent, *(args.spec.parent/name for name in ('art','references','layers')))
    runtime = new_dir(out/'runtime_4k')
    with Editor(args.editor) as ed:
        ed.change('project_import_psd',path=str(psd))
        objects = ed.all('objects')
        mesh = {x['name']:x['target'][5:] for x in objects if x['target'].startswith('mesh:')}
        if set(names)-mesh.keys():
            reject(f'unmapped artwork: {set(names)-mesh.keys()}')
        prepare(ed,objects,mesh)
        print('Sculpting eyes and mouth', flush=True)
        facial(ed,mesh,spec)
        print('Fitting calibrated 7 x 5 view grids',flush=True)
        grids = spatial(ed,spec,meta['parts'],mesh)
        signals = pendulums(ed,mesh)
        ed.change('project_save_as',path=str(out/(spec['id']+'.psd2live')))
        ed.change('project_export_model',output_directory=str(runtime))
    main = expressions(runtime,spec)
    report = inspect(main)
    report['grids'],report['secondary'] = grids,signals
    report['status'] = 'starting rig, manual review required'
    write(out/'rig.json',report)
    return {k:report[k] for k in ['passed','counts','textures','status','errors']}
