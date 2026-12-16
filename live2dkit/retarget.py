"""Transfer semantic motion without mesh IDs, images, identity coordinates or camera drift."""
from itertools import product
import math

from .files import digest, new_dir, read, reject, write
from .geometry import PITCH, YAW, point, validate


def calibrate(spec, data, blend):
    if not 0 <= blend <= 1:
        reject('blend must be between zero and one')
    left,right,chin = [spec['anchors'][n] for n in ('eyeScreenLeft','eyeScreenRight','chin')]
    rest = data['rest']
    source_width = rest['eyeR'][0]-rest['eyeL'][0]
    source_height = rest['chin'][1]-(rest['eyeR'][1]+rest['eyeL'][1])/2
    sx,sy = data['scale']
    if min(source_width, source_height, sx, sy) <= 0:
        reject('source must be in screen order, with y increasing downwards')
    kx = (right[0]-left[0])/(sx*source_width)
    ky = (chin[1]-(left[1]+right[1])/2)/(sy*source_height)
    table = {}
    for x,y in product(YAW,PITCH):
        key = f'{x}_{y}'
        pose = data['deltas'][key]
        table[key] = {}
        for name,coords in pose.items():
            if name not in rest or len(coords) != 3 or not all(math.isfinite(v) for v in coords):
                reject(f'bad correspondence {key}: {name}')
            if key=='0_0' and any(abs(v)>1e-4 for v in coords):
                reject('nonzero source rest displacement')
            table[key][name] = [round(coords[i]*k,6) for i,k in enumerate((kx,ky,kx))]
        if set(rest)!=set(pose):
            reject('material tracks must be complete: '+key)
    # Deliberately transfer only orbit, nose and mouth translation automatically.
    # Contour, mandible and hair require a separate decision about the visible tangent.
    result = {**spec,'corrections':{}}
    clean = {**spec,'corrections':{}}
    for field, landmark, track in [('orbitLeft','eyeScreenLeft','eyeL'),('orbitRight','eyeScreenRight','eyeR'),
                                   ('nose','nose','nose'),('lip','lip','mouth')]:
        corrections = {}
        x0,y0 = spec['anchors'][landmark]
        for x,y in product(YAW,PITCH):
            key = f'{x}_{y}'
            p = table[key]
            u,v = point(clean,'orbit' if field.startswith('orbit') else field,x0,y0,x,y)
            corrections[key] = [round(blend*(p[track][0]-p['collar'][0]+x0-u),5),
                                round(blend*(p[track][1]-p['collar'][1]+y0-v),5)]
        result['corrections'][field] = corrections
    for name, rows in spec.get('corrections',{}).items():
        if name in result['corrections']:
            reject('use the original unsolved calibration. Already present: '+name)
        result['corrections'][name] = rows
    return result, table, (kx,ky)


def retarget(args):
    spec = validate(read(args.spec))
    result, table, scale = calibrate(spec,read(args.tracks),args.blend)
    out = new_dir(args.out)
    write(out/'proposed.json', result)
    write(out/'motion.json', dict(units='px: screen right, down, near', delta=table))
    info = dict(input=digest(args.tracks), target=digest(args.spec), gain=scale, blend=args.blend,
                poses=len(table), tracks=len(table['0_0']), approval='requires rendered review')
    write(out/'calibration.json',info)
    return info
