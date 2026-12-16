"""Workspace scaffold and detached manifests. Basic commands have no Python package dependencies."""
import importlib.metadata
import platform
import re
import shutil
import sys
from pathlib import Path
from .files import ROOT, compare, hashed_tree, new_dir, read, reject, write


def doctor(args):
    packages = {}
    for row in (ROOT/'requirements.txt').read_text(encoding='utf-8').splitlines():
        if '==' not in row:
            continue
        name, pin = row.strip().split('==')
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            version = None
        packages[name] = {'wanted':pin,'found':version,'match':version==pin}
    return {'python':platform.python_version(),'planning_ready':sys.version_info>=(3,11),
            'packages':packages,'host':platform.system(), 'node':bool(shutil.which('node')),
            'modules':{n:(ROOT/'node_modules'/n/'package.json').is_file() for n in ('sharp','ag-psd','pngjs')},
            'ffmpeg_on_path':bool(shutil.which('ffmpeg')),
            'editor_file':args.editor.is_file() if args.editor else None,
            'note':'Inventory only. No editor, browser or camera has been launched.'}


def init(args):
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',args.name):
        reject('use a short ASCII id starting with a letter')
    path = new_dir(args.out)
    for sub in ('art','layers','references','runs','delivery'):
        (path / sub).mkdir()
    template = read(ROOT/'examples/Sprig.json')
    template['id'] = args.name
    template.pop('vectorFixture')
    template['canvas'] = [None,None]
    template['anchors'] = {k:[None,None] for k in template['anchors']}
    order = ['back hair','neck','topwear','ear-r','ear-l','face','eyewhite-r','eyewhite-l',
             'irides-r','irides-l','eyelash-r','eyelash-l','eyebrow-r','eyebrow-l','smile_lash-r',
             'smile_lash-l','nose','lip_closed','mouth','tongue_surface','upper_teeth','o_mouth',
             'side_hair_r','side_hair_l','front hair','bang_r','bang_c','bang_l','ornament']
    template['layers'] = [dict(name=n,file='layers/'+n+'.png',hidden=n in
                              {'mouth','tongue_surface','upper_teeth','o_mouth','smile_lash-r','smile_lash-l'},
                              editOnly=n=='o_mouth') for n in order]
    template['expressions'] = read(ROOT/'templates/expressions.json')
    write(path/'character.json', template)
    for f in ('brief.md','review.csv','exceptions.md','delivery.md','prompts.md'):
        shutil.copyfile(ROOT/'templates'/f,path/f)
    return {'folder':str(path),'next':'Fill brief.md, anchors, canvas and per-layer RGBA files. Remove unused optional mounts.'}


def outside(args):
    base, mf = args.folder.resolve(strict=True),args.manifest.resolve()
    if not base.is_dir() or mf.is_relative_to(base):
        reject('manifest must sit outside the asset directory')
    if (base/'.git').exists():
        reject('seal a delivery tree, not a Git checkout')
    return base,mf


def seal(args):
    base,mf = outside(args)
    inventory = hashed_tree(base)
    if not inventory:
        reject('empty delivery tree')
    write(mf,{'format':'live2dkit.sha256/1','files':inventory})
    return {'files':len(inventory),'manifest':str(mf)}


def verify(args):
    base,mf = outside(args)
    expected = read(mf)
    if expected.get('format') != 'live2dkit.sha256/1' or not expected.get('files'):
        reject('missing inventory')
    data = compare(expected['files'],hashed_tree(base))
    return {'passed':not (data['missing'] or data['changed'] or data['unexpected']),**data}
