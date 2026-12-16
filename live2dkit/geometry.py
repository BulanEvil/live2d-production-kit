"""Geometry in source pixels. Positive yaw = screen right. Positive pitch = look up."""
import csv
import itertools
import math
import re

from .files import new_dir, read, reject, write

YAW = (-36, -25, -15, 0, 15, 25, 36)
PITCH = (18, 9, 0, -9, -18)
FIELDS = {'face', 'nose', 'orbit', 'lip', 'side', 'hair', 'rear', 'neck', 'pin', 'ear'}
DEPTH = {'face': .22, 'orbit': .58, 'nose': .72, 'lip': .56, 'rear': -.31, 'hair': .47}


def ease(x):
    t = max(0., min(x, 1.))
    return t*t*t*(10-15*t+6*t*t)


def max_up(x):
    return 18 - 8*ease((abs(x)-9)/11)


def limit(yaw, pitch, enabled=True):
    max_x = 25 if enabled else 36
    x = max(-max_x, min(max_x, yaw))
    return x, min(max(-18, pitch), max_up(x) if enabled else 18)


def interpolate(x, domain, values):
    for i, (a, b) in enumerate(zip(domain, domain[1:])):
        if abs(x) <= b:
            v = values[i] + (values[i+1]-values[i])*(abs(x)-a)/(b-a)
            return math.copysign(v, x)
    return math.copysign(values[-1], x)


def native(spec, x, y):
    return (round(interpolate(x, (0,15,25,36), spec['yawKeys']), 6),
            round(interpolate(y, (0,9,18), spec['pitchKeys']), 6))


def validate(spec):
    if not re.fullmatch(r'[a-zA-Z][\w-]{0,47}', spec['id'], re.ASCII):
        reject('id must be a portable name')
    width, height = spec['canvas']
    if not all(type(n) is int and 0 < n <= 8192 for n in [width, height]):
        reject('bad canvas dimensions')
    points = spec['anchors']
    for label in ('eyeScreenLeft', 'eyeScreenRight', 'nose', 'lip', 'chin', 'crown', 'collar'):
        x, y = points[label]
        if not (0 <= x < width and 0 <= y < height):
            reject(f'outside original image: {label}')
    if points['eyeScreenLeft'][0] >= points['eyeScreenRight'][0]:
        reject('eye anchors are in screen order')
    heights = [points[k][1] for k in ('crown','eyeScreenLeft','nose','lip','chin','collar')]
    if sorted(set(heights)) != heights:
        reject('check crown to collar landmark order')
    for name, n in [('yawKeys', 4), ('pitchKeys', 3)]:
        a = spec[name]
        if len(a) != n or sorted(set(a)) != a or a[0] != 0 or a[-1] != 30:
            reject(f'{name} needs {n} strictly increasing keys, from 0 to 30')
    for name, triple in spec.get('cameras', {}).items():
        if (name not in ('half','face','mouth','turn') or len(triple) != 3 or
                not all(type(x) in (float,int) and math.isfinite(x) for x in triple) or triple[2] <= 0):
            reject('invalid camera: '+name)
    seen, targets = set(), set()
    for m in spec['mounts']:
        target = m.get('mesh') or m.get('deformer')
        if (not target or target in targets or bool(m.get('mesh')) == bool(m.get('deformer'))
                or m['id'] in seen or not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]*',m['id'])
                or m['field'] not in FIELDS or (m.get('deformer') and not m.get('from'))):
            reject(f'invalid or duplicate mount: {m}')
        nx, ny = m['grid']
        if any(type(q) is not int or q < 1 or q > 32 for q in (nx,ny)):
            reject('grid must use 1 to 32 cells per axis')
        seen.add(m['id'])
        targets.add(target)
    if not seen:
        reject('empty mount list')
    return spec


def point(spec, kind, px, py, yaw, pitch):
    """A shallow, orthographic starting field. Optional corrections use character-local pixels."""
    anchors = spec['anchors']
    left, right = anchors['eyeScreenLeft'], anchors['eyeScreenRight']
    span = right[0]-left[0]
    cx, cy = (left[0]+right[0])/2, (left[1]+right[1])/2
    face_h = anchors['chin'][1]-cy
    u, v = (px-cx)/span, (py-cy)/face_h
    a, b = map(math.radians, (yaw,pitch))
    depth = {**DEPTH, **spec.get('depth', {})}
    radius = depth.get(kind,depth['hair'])
    far = min(1,max(0,u*yaw/25))
    # A silhouette is a changing tangent, not a material landmark.
    if kind == 'face':
        edge = ease(abs(u)/1.02)
        jaw = ease(.12 + .82*v)
        radius += .19*jaw + .12*(1-edge)
        du = (1-.74*edge)*u*(math.cos(a)-1) + math.sin(a)*radius
        dv = -math.sin(b)*(.42+.18*jaw-.13*edge) + .06*math.sin(a)*math.sin(b)*u
    elif kind == 'neck':
        height = anchors['collar'][1]-anchors['chin'][1]
        joint = ease((anchors['collar'][1]-py)/(height*1.35))
        du = joint*.13*math.sin(a)
        dv = -joint*.12*math.sin(b)
    elif kind == 'ear':
        du = .10*math.sin(a) + u*(math.cos(a)-1)*(.55+.8*far)
        dv = -.14*math.sin(b)+.10*u*math.sin(a)*math.sin(b)
    elif kind in ('rear','hair','side','pin'):
        top = anchors['crown'][1]
        fall = ease((py-top)/(cy-top))
        tail = ease((py-cy)/face_h)
        if kind == 'rear':
            radius *= .55+.3*fall
        else:
            radius *= .52+.47*fall
        reach = 1-(.62 if kind == 'rear' else .28)*tail
        du = (radius*math.sin(a)+.46*u*(math.cos(a)-1))*reach
        dv = (-radius*math.sin(b)+.18*u*math.sin(b)*math.sin(a))*reach
    else:
        # Split pitch around yaw to avoid dragging the far eye on pure horizontal turns.
        z = radius*math.cos(.4*b)+v*math.sin(.4*b)
        du = u*(math.cos(a)-1)+z*math.sin(a)
        dv = v*(math.cos(b)-1)-radius*math.sin(b)+.34*math.sin(a)*math.sin(b)*u
        if kind == 'orbit':
            du -= .13*far*(u-(.5 if u>0 else -.5))
    # Optional measured residuals at each *authored* key, after removing source scale.
    corrections = spec.get('corrections',{})
    key = f'{yaw:g}_{pitch:g}'
    dx,dy = corrections.get(kind,{}).get(key,(0,0))
    if kind == 'orbit':
        lx,ly = corrections.get('orbitLeft',{}).get(key,(0,0))
        rx,ry = corrections.get('orbitRight',{}).get(key,(0,0))
        t = ease(u+.5)
        dx,dy = dx+lx+(rx-lx)*t, dy+ly+(ry-ly)*t
    return px+du*span+dx, py+dv*face_h+dy


def make_grid(box, cells):
    x,y,w,h = box
    cols, rows = cells
    return [(x+w*i/cols,y+h*j/rows) for j in range(rows+1) for i in range(cols+1)]


def jacobian(points, cols, rows, area):
    def cross(a,b,c):
        return ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/area
    if not area > 0 or len(points) != (rows+1)*(cols+1) or not all(math.isfinite(z) for p in points for z in p):
        reject('invalid control grid')
    det = math.inf
    for j in range(rows):
        for i in range(cols):
            k = (cols+1)*j+i
            a,b,c,d = [points[t] for t in (k,k+1,k+cols+2,k+cols+1)]
            det = min(det, cross(a,b,c), cross(b,c,d), cross(c,d,a), cross(d,a,b))
    return det


def plan(args):
    spec = validate(read(args.spec))
    out = new_dir(args.out)
    records = []
    fields = {'eyeScreenLeft':'orbit','eyeScreenRight':'orbit','nose':'nose','lip':'lip',
              'chin':'face','crown':'hair','collar':'neck'}
    poses = []
    for y,x in itertools.product(PITCH,YAW):
        u,v = native(spec,x,y)
        poses.append(dict(yaw=x,pitch=y,ParamAngleX=u,ParamAngleY=v,
                          nine=(abs(x) in (0,25) and abs(y) in (0,18)),
                          live_allowed=limit(x,y)==(x,y)))
        for mark,field in fields.items():
            ax,ay = spec['anchors'][mark]
            px,py = point(spec,field,ax,ay,x,y)
            records.append([x,y,u,v,mark,round(px,4),round(py,4),round(px-ax,4),round(py-ay,4)])
    write(out/'poses.json', poses)
    with (out/'tracks.csv').open('x', newline='', encoding='utf-8') as fp:
        cw = csv.writer(fp,lineterminator='\n')
        cw.writerow(['yaw','pitch','ParamAngleX','ParamAngleY','screen_anchor','x','y','dx','dy'])
        cw.writerows(records)
    return {'poses':len(poses),'nine':sum(p['nine'] for p in poses),'tracks':len(records),
            'scope':'predicted anchor tracks, not runtime samples'}
