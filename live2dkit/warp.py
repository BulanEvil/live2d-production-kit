"""Small authoring primitives for PSD2Live MCP. Control translations use the current bounds."""
from itertools import product
from math import hypot

from .files import reject
from .geometry import jacobian, make_grid, native, point, YAW, PITCH

X, Y = 'ParamAngleX', 'ParamAngleY'


def keys(axes):
    return [dict(zip(axes, values)) for values in product(*axes.values())]


def batches(studio, op, edits, size=64):
    for start in range(0,len(edits),size):
        result = studio.change(op, changes=edits[start:start+size])
        diag = (result or {}).get('geometry_diagnostics', {})
        if diag and not diag.get('safe', True):
            reject(f'editor flagged a fold in {edits[start]["target"]}. Inspect {diag}')


def reset(studio, obj, controls):
    """Copy neutral geometry only along the axes that we will replace."""
    axes = studio.call('workspace_inspect', scope='objects', target=obj).get('axes', {})
    if not set(axes).intersection(controls):
        return
    edits = []
    for target in keys(axes):
        src = {p:controls.get(p, v) for p,v in target.items()}
        if src != target:
            edits.append({'op':'copy', 'target':obj, 'from':src, 'key':target, 'channels':['geometry']})
    batches(studio, 'keyform_apply', edits)


def opacity(studio, obj, axes, fn):
    present = studio.call('workspace_inspect', scope='objects', target=obj).get('axes', {})
    axes = {k: sorted(set(axes.get(k,[])) | set(present.get(k,[]))) for k in sorted(set(axes)|set(present))}
    grid = keys(axes)
    batches(studio, 'keyform_apply', [dict(target=obj, op='seed', key=k) for k in grid
            if any(v not in present.get(p, []) for p,v in k.items())])
    batches(studio, 'keyform_apply', [dict(target=obj, op='set', key=k, channels={'opacity':fn(k)}) for k in grid])


def translations(base, goal):
    """Each transaction uses the pre-transaction extent. Recompute between batches of 16."""
    current = base.copy()
    def size():
        return [max(ax)-min(ax) for ax in zip(*current)]
    deltas = [(q[0]-p[0],q[1]-p[1]) for p,q in zip(base,goal)]
    mean = tuple(sum(axis)/len(axis) for axis in zip(*deltas))
    if hypot(*mean) > 1.e-6:
        width,height = size()
        yield [{'type':'translate','delta':[mean[0]/width,mean[1]/height]}]
        current = [(x+mean[0],y+mean[1]) for x,y in current]
    todo = [n for n,(a,b) in enumerate(zip(current,goal)) if hypot(a[0]-b[0],a[1]-b[1])>1.e-6]
    for i in range(0,len(todo),16):
        w,h = size()
        if min(w,h) < 1.e-8:
            reject('collapsed warp extent')
        ops = []
        for n in todo[i:i+16]:
            dx, dy = goal[n][0]-current[n][0], goal[n][1]-current[n][1]
            ops.append(dict(type='translate',delta=[round(dx/w,8),round(dy/h,8)],selection={'indices':[n]}))
            current[n] = goal[n]
        yield ops


def mount(studio, name, parent, box, cells, samples, absolute=False):
    """parent is a deformer id or a list of mesh ids. Local mounts keep inherited coordinates."""
    cols,rows = cells
    scope = (dict(meshes=[], add_to='parent_of_deformer', deformer_id=parent)
             if isinstance(parent,str) else dict(meshes=parent, add_to='parent_of_selected'))
    if absolute:
        anchor = 'Stage' + name
        studio.change('canvas_rotation',id=anchor,name=anchor,origin=[0.,0.],angle=0.,**scope)
    studio.change('canvas_warp',id=name,name=name,rows=rows,columns=cols,
                  bounds=dict(zip(('x','y','w','h'),box)),**scope)
    obj = 'warp:' + name
    base = make_grid(box, cells)
    batches(studio,'keyform_apply',[dict(op='seed',key=k,target=obj) for k,_ in samples])
    worst = 1.
    ops = []
    for key, fn in samples:
        goal = [fn(x,y) for x,y in base]
        ratio = jacobian(goal,cols,rows,box[2]*box[3]/(cols*rows))
        if ratio <= 0:
            reject(f'{name} reverses or collapses at {key}: {ratio}')
        worst = min(worst,ratio)
        ops.extend(dict(target=obj,key=key,operations=steps) for steps in translations(base,goal))
    batches(studio,'rig_deform',ops,28)
    return {'id':name,'keys':len(samples),'min_planned_jacobian':round(worst,6)}


def spatial(studio, spec, pages, mesh):
    results = []
    for m in spec['mounts']:
        names = m.get('from') or [m['mesh']]
        boxes = [pages[n]['xyxy'] for n in names]
        l,t,r,b = [op(col) for op,col in zip((min,min,max,max),zip(*boxes))]
        pad = max(4,(r-l)*.035)
        box = m.get('box',[l-pad,t-pad,r-l+2*pad,b-t+2*pad])
        parent = m.get('deformer') or [mesh[m['mesh']]]
        samples = []
        for pitch,yaw in product(PITCH, YAW):
            ax,ay = native(spec,yaw,pitch)
            def fn(x,y,a=yaw,b=pitch,kind=m['field']):
                return point(spec,kind,x,y,a,b)
            samples.append(({X:ax,Y:ay},fn))
        stat = mount(studio,'View'+m['id'],parent,box,m['grid'],samples,True)
        print(stat,flush=True)
        results.append(stat)
    return results
