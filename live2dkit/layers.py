"""Read-only raster checks on PSD content. Do not register or resize a mismatched reference."""
from pathlib import Path

from .files import check_file, digest, new_dir, read, reject, write


def inventory(file):
    from psd_tools import PSDImage
    psd = PSDImage.open(file)
    meta = read(Path(str(file) + '.json'))
    if list(psd.size) != meta['frame_size']:
        reject(f'sidecar canvas mismatch: {file.name}')
    if any(layer.is_group() for layer in psd):
        reject('use flat per-part PSDs for this check')
    names = [layer.name for layer in psd]
    if not names or any(not p.strip() for p in names) or len(set(names)) != len(names):
        reject('missing or duplicate PSD layer')
    for k in ('parts', 'rig_plan'):
        if set(names) != set(meta[k]):
            reject(f'{k} differs from PSD: {set(names) ^ set(meta[k])}')
    for layer in psd:
        if list(layer.bbox) != meta['parts'][layer.name]['xyxy']:
            reject(f'bad sidecar bounds: {layer.name}')
    return psd, meta, names


def layers(args):
    import cv2
    import numpy as np
    from PIL import Image
    edit, bind, ref = map(check_file,(args.edit, args.binding, args.neutral))
    if edit == bind:
        reject('supply both the editing PSD and the binding PSD')
    if ref.name == 'Reassembled.png':
        reject('supply a separate approved neutral or the original vector rendering')
    out = new_dir(args.out, edit.parent, bind.parent)
    art, _, e = inventory(edit)
    psd, metadata, b = inventory(bind)
    if art.size != psd.size or [n for n in e if n in b] != b:
        reject('inconsistent PSD dimensions, order or missing editable parts')
    hidden = set(metadata.get('hidden_at_rest', []))
    if args.exclude is not None:
        hidden = {p for p in args.exclude.split(',') if p}
    if hidden - set(b):
        reject(f'unknown neutral exclusions: {hidden - set(b)}')
    def canvas():
        return Image.new('RGBA', psd.size, (226,230,236,255))
    truth, rest = canvas(), canvas()
    with Image.open(ref) as image:
        if image.size != psd.size:
            reject('neutral dimensions differ. No alignment or resize is performed.')
        truth.alpha_composite(image.convert('RGBA'))
    findings, islands, empty = [], 0, []
    for layer in psd:
        rgba = layer.composite(force=True).convert('RGBA')
        binary = (np.array(rgba)[:,:,3] > 24).astype('uint8')
        pixels = int(binary.sum())
        if not pixels:
            empty.append(layer.name)
        debris = 0
        if pixels > 500:
            _, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
            debris = int((stats[1:,cv2.CC_STAT_AREA] < 25).sum())
        islands += debris
        findings.append(dict(name=layer.name, pixels=pixels, islands=debris))
        if layer.name not in hidden:
            rest.alpha_composite(rgba, (layer.left,layer.top))
    diff = np.abs(np.asarray(rest, dtype='int16')[:,:,:3] - np.asarray(truth, dtype='int16')[:,:,:3])
    mae = float(diff.mean())
    # Compare before rounding. A neutral pass leaves dynamic and aesthetic review open.
    report = dict(passed=not empty and mae <= 8 and not islands, mae=mae, threshold=8,
                  debris=islands, empty=empty, editing_layers=len(e), binding_layers=len(b),
                  edit_only=sorted(set(e)-set(b)), hidden=sorted(hidden), reference_sha256=digest(ref),
                  p99=float(np.percentile(diff.max(axis=2),99)), scope='static registered neutral only')
    write(out/'layers.json', {**report,'parts':findings})
    return report
