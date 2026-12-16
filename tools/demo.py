"""One reproducible vertical slice. Run in a fresh directory with explicit local programs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--editor',type=Path,required=True)
    p.add_argument('--vendor',type=Path,required=True)
    p.add_argument('--browser',type=Path)
    p.add_argument('--ffmpeg',type=Path,help='Also render and decode half, turn and subtle expression demonstrations')
    args = p.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(ROOT):
        p.error('choose a new demo directory outside the checkout')
    editor, vendor = args.editor.resolve(strict=True), args.vendor.resolve(strict=True)
    browser = ['--browser',args.browser.resolve(strict=True)] if args.browser else []
    ff = args.ffmpeg.resolve(strict=True) if args.ffmpeg else None
    node = shutil.which('node')
    if not node:
        p.error('install Node.js and run npm ci')
    out.mkdir(parents=True)
    py = [sys.executable,'-B','-X','utf8']
    report = []

    def execute(*args):
        print('>>>',*args,flush=True)
        subprocess.run(args,cwd=ROOT,check=True)
        report.append(str(args[6]) if len(args)>6 and args[4]=='-m' else Path(args[4] if args[0]==sys.executable else args[1]).name)

    def kit(*args):
        execute(*py,'-m','live2dkit',*args)

    spec = ROOT/'examples/Sprig.json'
    art, build = out/'source',out/'build'
    bind = art/'AutoRig/Sprig.psd'
    model = build/'runtime_4k/Sprig.model3.json'
    kit('plan',spec,'--out',out/'plan')
    execute(node,ROOT/'tools/assemble.cjs',spec,art)
    kit('layers',art/'Sprig.psd',bind,art/'VectorNeutral.png','--out',out/'static')
    kit('rig',spec,bind,'--editor',editor,'--out',build)
    kit('audit',model,'--strict','--out',out/'audit')
    kit('readback',build/'Sprig.psd2live',model.parent/'Sprig.cmo3','--editor',editor,'--out',out/'readback')
    kit('probe',model,'--spec',spec,'--vendor',vendor,*browser,'--stress','--out',out/'review')
    kit('preview',model,'--spec',spec,'--vendor',vendor,'--out',out/'preview')
    execute(*py,ROOT/'tools/check_preview.py',out/'preview',*browser,'--out',out/'checks')
    if ff:
        for kind in ('half','turn','quiet'):
            extra = ['--closed','--scale','.8'] if kind != 'quiet' else []
            kit('film',model,'--spec',spec,'--vendor',vendor,*browser,'--ffmpeg',ff,'--shot',kind,*extra,'--out',out/kind)
    info = json.loads((out/'review/probe.json').read_text(encoding='utf-8'))
    if info['touches']['uniqueFrames'] or info['blinkOverrides']:
        raise RuntimeError('Inspect the sample’s dynamic exceptions in review/probe.json.')
    (out/'steps.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('Local preview:',out/'preview/index.html')


if __name__ == '__main__':
    main()
