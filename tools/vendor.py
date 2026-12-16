"""Combine a locally supplied Cubism Web Core with two verified npm browser distributions."""
import argparse
import base64
import hashlib
import io
from pathlib import Path
import shutil
import tarfile
from urllib.request import urlopen

PIN = (
    ('pixi.js','6.5.10','dist/browser/pixi.min.js',
     'Z2mjeoISml2iuVwT1e/BQwERYM2yKoiR08ZdGrg8y5JjeuVptfTrve4DbPMRN/kEDodesgQZGV/pFv0fE9Q2SA=='),
    ('pixi-live2d-display','0.4.0','dist/cubism4.min.js',
     'xeYC6y4Y0Bxe9ksWNlGFZC1rII/MPrzPQK7t1c3ubA8RhkOISIqHJl38fNumXqhGEs+yItmgDOkFT+9dsyGDjA=='),
)


def download(name, version, js, expected):
    url = f'https://registry.npmjs.org/{name}/-/{name}-{version}.tgz'
    with urlopen(url, timeout=45) as r:
        data = r.read(8*1024*1024)
    if hashlib.sha512(data).digest() != base64.b64decode(expected):
        raise ValueError(f'integrity mismatch: {name}')
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as pack:
        for member, output in ((js, Path(js).name),('LICENSE',name+'.LICENSE.txt')):
            item = pack.getmember('package/'+member)
            if not item.isfile() or not 0 < item.size <= 2*1024*1024:
                raise ValueError(f'invalid npm artifact: {member}')
            files[output] = pack.extractfile(item).read()
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--core',type=Path,required=True,help='Your local live2dcubismcore.min.js')
    ap.add_argument('--out',type=Path,required=True)
    args = ap.parse_args()
    if not args.core.is_file() or args.core.name not in ('live2dcubismcore.js','live2dcubismcore.min.js'):
        ap.error('supply the Core file from your Web SDK')
    if args.out.exists() or args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        ap.error('use a fresh destination outside the repository')
    files = {}
    for entry in PIN:
        files.update(download(*entry))
    args.out.mkdir(parents=True)
    shutil.copyfile(args.core,args.out/args.core.name)
    for name, data in files.items():
        (args.out/name).write_bytes(data)
    (args.out/'NOTICE.txt').write_text(
        'Cubism Core supplied locally. Retain its header and applicable SDK terms.\n'
        'https://www.live2d.com/en/sdk/download/web/\n'
        'PixiJS 6.5.10 and pixi-live2d-display 0.4.0. See the two LICENSE files.\n', encoding='utf-8')
    print('Local vendor folder ready:', args.out)


if __name__ == '__main__':
    main()
