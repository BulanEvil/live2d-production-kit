"""Build local-only bundles, exercise actual Cubism geometry, and render fixed-step movies."""
import base64
import csv
from contextlib import contextmanager
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .audit import inspect
from .files import ROOT, check_file, digest, new_dir, read, reject, safe, write
from .geometry import validate
from .motion import decode_stress, export

VENDORS = {'core.js':['live2dcubismcore.min.js','live2dcubismcore.js'],
           'pixi.js':['pixi.min.js'], 'adapter.js':['cubism4.colors.min.js','cubism4.min.js']}


def bundle(model, profile):
    info = inspect(model)
    if not info['passed']:
        reject(info['errors'])
    encoded = {}
    for name, expected in info['resources'].items():
        file = safe(model.parent,name)
        if digest(file) != expected:
            reject(f'file changed during packing: {name}')
        encoded[name] = base64.b64encode(file.read_bytes()).decode('ascii')
    return {'name':model.name.removesuffix('.model3.json'), 'entry':model.name, 'profile':profile,
            'hash':info['moc_sha256'], 'files':encoded}


def assemble(args, folder, interactive):
    vendor = args.vendor.resolve(strict=True)
    calibration = args.calibration
    if args.spec:
        spec = validate(read(args.spec))
        if not args.model.name == spec['id']+'.model3.json':
            reject('profile id does not match the foreground model')
        calibration = {key: spec[key] for key in ('yawKeys','pitchKeys','cameras') if key in spec}
    packs = [bundle(args.model, calibration)]
    if interactive and args.before:
        packs.append(bundle(args.before, calibration))
    for dest, candidates in VENDORS.items():
        source = next((vendor/k for k in candidates if (vendor/k).is_file()),None)
        if source is None:
            reject('missing vendor file: ' + ' or '.join(candidates))
        shutil.copyfile(check_file(source),folder/dest)
    for note in ('NOTICE.txt','pixi.js.LICENSE.txt','pixi-live2d-display.LICENSE.txt'):
        if (vendor/note).is_file():
            shutil.copyfile(vendor/note,folder/note)
    (folder/'models.js').write_text('const Models='+json.dumps(packs,ensure_ascii=True)+';\n',encoding='utf-8')
    sub = ['index.html','style.css','workbench.js'] if interactive else ['sampler.html','probe.js']
    for name in sub+['runtime.js','motion.js']:
        shutil.copyfile(ROOT/'web'/name,folder/name)
    return [p['hash'] for p in packs]


def preview(args):
    out = new_dir(args.out, args.model.parent, args.vendor, *([args.before.parent] if args.before else []))
    hashes = assemble(args,out,True)
    return {'index':str(out/'index.html'),'models':hashes,'contains_private_runtime':True}


@contextmanager
def session(args, film=False):
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory(prefix='l2kit-preview-') as tmp:
        folder = Path(tmp)
        hashes = assemble(args,folder,False)
        with sync_playwright() as pw:
            flags = ['--enable-gpu']
            if args.software:
                flags += ['--use-angle=swiftshader','--enable-unsafe-swiftshader']
            elif sys.platform=='win32':
                flags += ['--use-angle=d3d11']
            browser = pw.chromium.launch(executable_path=str(check_file(args.browser)) if args.browser else None,
                                         args=flags)
            try:
                page = browser.new_page(offline=True,viewport={'width':900,'height':900})
                errors = []
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto((folder/'sampler.html').as_uri()+('#film' if film else ''))
                page.wait_for_function('!!window.stage || !!window.failure', timeout=45000)
                fail = page.evaluate('window.failure')
                if errors or fail:
                    raise RuntimeError(str(errors or fail))
                if page.evaluate('stage.hash')!=hashes[0]:
                    reject('unexpected model in sampler')
                yield page
                if errors:
                    raise RuntimeError(str(errors))
            finally:
                browser.close()


def probe(args):
    out = new_dir(args.out,args.model.parent,args.vendor)
    with session(args) as page:
        for name,cmd in [('Nine','sheet("full",false)'),('All35','sheet("full",true)'),
                         ('Bare','sheet("bare",false)'),('Rear','sheet("rear",false)'),('Face','faceSheet()'),
                         ('Mouth','detailSheet("mouth")'),('Blink','detailSheet("blink")')]:
            (out/(name+'.png')).write_bytes(base64.b64decode(page.evaluate(cmd)))
        dry = decode_stress(read(args.drive)) if args.drive else None
        if not 0 <= args.warmup <= 3600:
            reject('warmup must be between 0 and 3600')
        controls = {'stress':bool(args.stress or args.seams or args.drive),
                    'seams': read(args.seams) if args.seams else [],
                    'drive': dry, 'warmup':args.warmup}
        result = page.evaluate('config=>testRig(stage,config)',controls)
        trace = result.pop('trace')
        if trace:
            drive = [f['input'] for f in trace]
            write(out/'drive.json',drive)
            result['drive_sha256'] = digest(out/'drive.json')
            result['warmup_steps'] = args.warmup
            with (out/'outputs.csv').open('x',encoding='utf-8',newline='') as fp:
                writer = csv.writer(fp,lineterminator='\n')
                writer.writerow(['frame',*trace[0]['output']])
                for i,row in enumerate(trace):
                    writer.writerow([i,*row['output'].values()])
            # Save critical frames plus both neighbors, with exactly the same physics history.
            indices = {0,180,420,1080,1559,1619,1679}
            for c in range(len(controls['seams'])):
                for method in ('fixed','tracked'):
                    found = [e for e in result['seamEvents'] if e['cut']==c and e['method']==method]
                    if found:
                        indices.add(found[0]['frame'])
                        indices.add(max(found,key=lambda e:e['gap'] or 0)['frame'])
            for group in result['touches']['byOutput'].values():
                if group:
                    indices.update([group[0],group[-1]])
            for issue in result['samples']:
                if issue['label']=='stress1680':
                    indices.add(issue['index'])
            chosen = sorted({j for i in indices for j in (i-1,i,i+1) if 0<=j<len(drive)})
            captures = new_dir(out/'frames')
            page.reload()
            page.wait_for_function('!!window.stage || !!window.failure', timeout=45000)
            if page.evaluate('window.failure'):
                reject(page.evaluate('window.failure'))
            shots = page.evaluate('([seq,ids,n])=>captureSequence(seq,ids,n)',[drive,chosen,args.warmup])
            worst = 0.
            for j in chosen:
                frame = shots[str(j)]
                (captures/f'F{j:04}.png').write_bytes(base64.b64decode(frame['png']))
                for k,v in trace[j]['output'].items():
                    worst = max(worst,abs(v-frame['values'][k]))
            result['replay'] = dict(frames=chosen,max_output_delta=worst)
            if worst > 1.e-5:
                result['passed'] = False
                result['problems']['replay drift'] = 1
        result['driver'] = digest(args.drive) if args.drive else digest(ROOT/'web/probe.js')
        result['scripts'] = {f:digest(ROOT/'web'/f) for f in ('probe.js','motion.js','runtime.js','sampler.html')}
        result['calibration'] = digest(args.spec) if args.spec else args.calibration
        result['resources'] = inspect(args.model)['resources']
        if args.seams:
            result['seam_config'] = digest(args.seams)
            write(out/'seam-frames.json',result.pop('seamEvents'))
        write(out/'probe.json', result)
        result.pop('samples')
        result.pop('ranges')
        result.pop('resources')
        result.pop('response')
        if result['touches']:
            result['touches']['byOutput'] = {k:len(v) for k,v in result['touches']['byOutput'].items()}
        return result


def film(args):
    if not 0 < args.scale <= 1:
        reject('scale must be in (0, 1]')
    ff = check_file(args.ffmpeg)
    out = new_dir(args.out,args.model.parent,args.vendor)
    frames = {'half':1200, 'turn':480, 'quiet':960}[args.shot]
    label = args.model.name.removesuffix('.model3.json')+'-'+args.shot
    target = out/(label+'.mp4')
    opt = dict(shot=args.shot,scale=args.scale,closed=args.closed,physics=args.shot!='quiet',live=True)
    args_ff = [ff,'-hide_banner','-loglevel','error','-n','-f','image2pipe','-framerate','60',
               '-c:v','mjpeg','-i','pipe:0','-an','-vf',
               'scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p',
               '-c:v','libx264','-preset','fast','-threads','6','-crf','14','-g','120',
               '-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709',
               '-movflags','+faststart',target]
    with session(args,True) as page:
        moc = page.evaluate('opts=>prepare(opts)',opt)
        payload = page.evaluate("""([n,opt])=>({
            defaults:stage.defaults,outputs:stage.outputs,
            samples:Array.from({length:n+1},(_,i)=>StudioMotion.sample(i/60,
                {...opt,profile:stage.profile},stage.expressions,stage.defaults))
        })""",[frames,opt])
        motion = export(out/(label+'.motion3.json'),**payload)
        checkpoints = {}
        with subprocess.Popen(args_ff,stdin=subprocess.PIPE) as proc:
            for i in range(frames):
                buf = base64.b64decode(page.evaluate('i=>take(i)',i))
                proc.stdin.write(buf)
                if i in (0,frames//4,frames//2,3*frames//4,frames-1):
                    values = page.evaluate('stage.actual()')
                    oral = {k:v for k,v in values.items() if re.match('Param(Mouth|Cheek|Jaw|Tongue|Lip)',k)}
                    if args.closed and (oral.get('ParamMouthOpenY') != 0 or (i and oral!=checkpoints[0])):
                        reject('mouth did not stay at rest')
                    checkpoints[i] = oral
            proc.stdin.close()
            if proc.wait()!=0:
                raise RuntimeError('FFmpeg encoding failed')
    probe = subprocess.run([ff,'-nostdin','-v','info','-nostats','-xerror','-i',target,
                            '-f','null','-'],stderr=subprocess.PIPE,check=True)
    message = probe.stderr.decode('utf8','replace')
    if not re.search(rf'frame=\s*{frames}\b',message) or not re.search('Video: h264.*1600x1600.*60 fps',message):
        reject('decoded duration, frame rate, codec or dimensions differ')
    result = dict(file=target.name,sha256=digest(target),moc=moc,
                  mode=opt,motion=motion,decoded_frames=frames,fps=60,seconds=frames/60,oral=checkpoints)
    write(out/'film.json',result)
    return {k:v for k,v in result.items() if k!='oral'}
