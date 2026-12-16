"""Audit Git-visible files, or a source archive extracted to a clean folder. No network."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EXACT = {'.gitattributes','.gitignore','AGENTS.md','NOTICE.md','README.md','package.json',
         'package-lock.json','requirements.txt','requirements-lock.txt','profiles/README.md',
         'skills/live2d-production/SKILL.md','examples/Sprig.svg','examples/Sprig.json',
         'tests/motion.cjs','templates/expressions.json','templates/tracking.csv','templates/review.csv',
         'templates/delivery.md','templates/brief.md','templates/prompts.md','templates/exceptions.md',
         'profiles/alan-r19/seams.json'}
ALLOW = re.compile(
    r'(?:live2dkit/[a-z_]+\.py|tools/(?:[a-z_]+\.py|assemble\.cjs)|tests/test_[a-z_]+\.py|'
    r'docs/\d\d-[a-z-]+\.md|web/[a-z]+(?:\.css|\.js|\.html)|reports/(?:Sprig|alan-r19|bocchi-rc4e)\.json|'
    r'profiles/(?:alan-r19|bocchi-rc4e)/(?:lock\.json|(?:axes|expressions|layers|parameters|physics|tracking)\.csv))')
SENSITIVE = [
    r'(?i)\b[A-Z]:[\\/]',r'(?i)/(?:home|Users)/[^/\s]+/',r'(?i)\bDESKTOP-[A-Z0-9]{6,12}\b',
    r'(?i)-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',r'github_pat_[a-zA-Z0-9_]{16,}',
    r'\bgh[opsur]_[A-Za-z0-9]{24,}',r'\bsk-[A-Za-z0-9_-]{32,}',r'(?i)Bearer [a-z0-9_.-]{24,}',
    r'(?i)(?:https?|ssh)://[^/\s]+:[^/\s]+@',r'(?i)(?:api_key|token|password)\s*[:=]\s*["\x27][^"\x27]{12,}',
    r'(?i)data:(?:application|image)/[-\w+.]+;base64,[A-Za-z0-9+/]{80,}',r'[A-Za-z0-9+/]{512,}']
GALLERY = {'Sprig-Nine.png','Sprig-Blink.png','Sprig-Mouth.png'}


def require(value, message):
    if not value:
        raise ValueError(message)


def listing():
    if (ROOT/'.git').exists():
        raw = subprocess.check_output(['git','ls-files','-z','--cached','--others','--exclude-standard'],cwd=ROOT)
        return {s for s in raw.decode('utf-8').split('\0') if s}
    excluded = {'node_modules','.venv','__pycache__'}
    return {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()
            and not excluded.intersection(p.relative_to(ROOT).parts)}


def audit(root, files):
    require(EXACT<=files, 'missing: '+str(EXACT-files))
    gallery = json.loads((root/'reports/Sprig.json').read_text(encoding='utf-8'))['gallery_sha256']
    require(set(gallery)==GALLERY,'unreviewed gallery images')
    total,links = 0,0
    for name in sorted(files):
        p = root/name
        require(p.resolve()==p and p.is_file() and p.is_relative_to(root),'link or missing: '+name)
        data = p.read_bytes()
        total += len(data)
        if name in {'docs/gallery/'+k for k in GALLERY}:
            require(sha256(data).hexdigest()==gallery[p.name],'image differs from demo record: '+name)
            continue
        require(name in EXACT or ALLOW.fullmatch(name),'outside approved source paths: '+name)
        require(0<len(data)<512*1024 and b'\x00' not in data,'binary, empty or oversized: '+name)
        content = data.decode('utf-8')
        if name!='tools/check_release.py':
            for i,pattern in enumerate(SENSITIVE):
                require(not re.search(pattern,content),f'private or embedded data check {i}: {name}')
        if name.endswith('.md'):
            for raw in re.findall(r'\]\(([^)\s]+)\)|\bsrc="([^"]+)"',content):
                url = unquote(raw[0] or raw[1]).split('#')[0]
                if not url or url.startswith('https://'):
                    continue
                target = (p.parent/url).resolve()
                require(target.is_relative_to(root) and target.relative_to(root).as_posix() in files,
                        'missing relative link in '+name+': '+url)
                links += 1
        if name.endswith('.json'):
            json.loads(content)
        if name.endswith('.py'):
            compile(content,name,'exec')
    for f in ['probe.js','motion.js','runtime.js','sampler.html']:
        for report in ('Sprig','alan-r19','bocchi-rc4e'):
            record = json.loads((root/'reports'/(report+'.json')).read_text(encoding='utf-8'))
            require(record['probe']['scripts'][f]==sha256((root/'web'/f).read_bytes()).hexdigest(),
                    f'probe script no longer matches {report}: {f}. Retest before publishing.')
    return dict(files=len(files),local_links=links,bytes=total)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zip',type=Path,help='Also verify a git archive against the checkout')
    args = p.parse_args()
    files = listing()
    facts = audit(ROOT,files)
    if args.zip:
        with ZipFile(args.zip) as archive:
            prefix = 'live2d-production-kit/'
            entries = [info.filename for info in archive.infolist() if not info.is_dir()]
            require(len(set(entries))==len(entries),'duplicate ZIP member')
            require(set(entries)=={prefix+name for name in files},'ZIP member list differs')
            for key in entries:
                require(archive.read(key)==(ROOT/key[len(prefix):]).read_bytes(),'ZIP content differs: '+key)
            facts['zip_sha256'] = sha256(args.zip.read_bytes()).hexdigest()
    print(json.dumps(facts,indent=2))


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError) as exc:
        sys.exit(str(exc))
