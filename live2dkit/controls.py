"""An editable starting rig for the documented semantic layer vocabulary."""
from math import radians, sin
from .geometry import PITCH, YAW, ease, native
from .warp import keys, mount, opacity, reset, X, Y

OPEN, FORM = 'ParamMouthOpenY', 'ParamMouthForm'
OPEN_KEYS = [0,.025,.055,.095,.12,.18,.25,.35,.5,.65,.82,1]
FORM_KEYS = [-1,-.45,-.35,-.16,-.06,0,.2,.45,.65,1]
LIDS = [0,.035,.06,.09,.12,.15,.18,.2,.22,.23,.235,.24,.25,.29,.35,.45,.55,.7,.85,1]


def panel(ed, mesh, name, axes, deform, cells=(4,2), frame=None):
    l,t,r,b = frame or ed.call('mesh_get_topology', target='mesh:'+mesh, limit=64)['bounds']
    w,h = r-l,b-t
    poses = []
    for key in keys(axes):
        def sample(x,y,k=key):
            u,v = deform((x-l)/w,(y-t)/h,k)
            return l+w*u,t+h*v
        poses.append((key,sample))
    return mount(ed,name,[mesh],[l,t,w,h],cells,poses)


def prepare(ed, objs, mesh):
    available = {o['target'] for o in objs}
    inputs = {p['id'] for p in ed.all('parameters')}
    if not {X,Y,FORM,OPEN,'ParamEyeLOpen','ParamEyeROpen'} <= inputs:
        raise ValueError('automatic eye/mouth controls missing. Check semantic layer names.')
    additions = [('ParamEyeLSmile',0),('ParamEyeRSmile',0),('ParamCheekPuff',0),('ParamMouthX',-1)]
    for p,lo in additions:
        if p not in inputs:
            ed.change('parameter_create',parameter_id=p,name=p,min=lo,max=1.,default=0.)
    for obj in sorted(available):
        if obj.startswith('warp:'):
            reset(ed,obj,{X:0.,Y:0.})
        if obj.startswith('mesh:ArtMeshMouth_lip_'):
            reset(ed,obj,{OPEN:0.,FORM:0.})
            opacity(ed,obj,{},lambda k:0.)
    parents = {'lip_closed':'DeformMouthShapeBoth', 'smile_lash-l':'DeformEyeShapeL',
               'smile_lash-r':'DeformEyeShapeR', 'upper_teeth':'DeformMouthShapeBoth',
               'tongue_surface':'DeformMouthShapeBoth'}
    for name,parent in parents.items():
        if name in mesh:
            obj = ed.call('workspace_inspect',scope='objects',target='mesh:'+mesh[name])
            if obj['parent'] != parent:
                ed.change('object_edit_appearance',edits=[dict(action='bind',kind='mesh',
                          id=mesh[name],parent_id=parent,space='canvas')])


def facial(ed, mesh, spec):
    for side in ('L','R'):
        op = 'ParamEye'+side+'Open'
        sm = 'ParamEye'+side+'Smile'
        part = lambda name: mesh[name+'-'+side.lower()]
        blink = {op:LIDS,sm:[0.,1.]}
        def bounds(name):
            return ed.call('mesh_get_topology',target='mesh:'+part(name),limit=64)['bounds']
        _,lt,_,lb = bounds('eyelash')
        _,ct,_,cb = bounds('smile_lash')
        _,wt,_,wb = bounds('eyewhite')
        ed.change('rig_edit_structure',edits=[
            dict(action='static',kind='mesh',id=part('irides'),masked_by=[part('eyewhite')],invert_mask=False)])
        def contact(u,k):
            arch = 4*u*(1-u)
            return ct+(cb-ct)*(.24+.49*arch-k[sm]*(.06+1.13*arch))
        def eyelid(u,v,k):
            h = .066+.934*k[op]**1.19
            # Attenuate curvature while the mask flattens. A thin curved strip can
            # invert actual ArtMesh triangles even when all control cells pass.
            mid = contact(.5,k)
            center = mid + (contact(u,k)-mid)*.32*ease((k[op]-.07)/.48)
            return u, h*v+(1-h)*(center-wt)/(wb-wt)
        def lash(u,v,k):
            t = ease((k[op]-.16)/.84)
            upper = .15+.75*(2*u-1)**2
            narrow = (contact(u,k)-lt)/(lb-lt)+.54*(v-upper)
            return u, v*t+(1-t)*narrow
        for role in ('eyewhite','eyelash','irides','smile_lash'):
            mid = part(role)
            obj = 'mesh:'+mid
            if role in ('eyelash','eyewhite'):
                reset(ed,obj,{op:1.})
            if role == 'eyewhite':
                panel(ed,mid,'Lid'+side,blink,eyelid)
            if role in ('eyewhite','irides'):
                opacity(ed,obj,{op:LIDS},lambda k:ease((k[op]-.105)/.137))
            if role == 'eyelash':
                opacity(ed,obj,{op:LIDS},lambda k:ease((k[op]-.095)/.101))
                panel(ed,mid,'Lash'+side,blink,lash,(8,2))
            if role == 'smile_lash':
                opacity(ed,obj,{op:LIDS},lambda k:1-ease((k[op]-.095)/.101))
                panel(ed,mid,'BlinkArc'+side,{sm:[0.,1.]},
                      lambda u,v,k:(u,v-k[sm]*(.06+1.13*4*u*(1-u))), (6,1))
    # All intraoral panels use the cavity bounds. Scaling a tooth around its
    # own center lets it escape the mouth during rounded or tiny openings.
    cavity = ed.call('mesh_get_topology', target='mesh:'+mesh['mouth'], limit=64)['bounds']
    inner = [name for name in ('upper_teeth','tongue_surface') if name in mesh]
    if inner:
        ed.change('rig_edit_structure', edits=[
            dict(action='static',kind='mesh',id=mesh[n],masked_by=[mesh['mouth']],invert_mask=False)
            for n in inner])
    for role in ('mouth','lip_closed','upper_teeth','tongue_surface'):
        if role not in mesh:
            continue
        mid = mesh[role]
        obj = 'mesh:'+mid
        if role == 'mouth':
            reset(ed,obj,{OPEN:1.,FORM:0.})
        axis = {OPEN:OPEN_KEYS, FORM:FORM_KEYS}
        if role == 'lip_closed':
            opacity(ed,obj,{OPEN:OPEN_KEYS},lambda k:1-ease((k[OPEN]-.015)/.075))
            panel(ed,mid,'Corners',{FORM:FORM_KEYS},lambda u,v,k:
                  (.5+(u-.5)*(1+.11*k[FORM]), v-.46*k[FORM]*(2*u-1)**2),(6,1))
        else:
            lo,hi = {'mouth':(.018,.09),'upper_teeth':(.12,.49),'tongue_surface':(.085,.34)}[role]
            # CMO3 inserts an intermediate tongue opacity key at .15. Author it
            # explicitly, preserving the straight segment without a 13th geometry row.
            fade_keys = sorted(OPEN_KEYS+[.15]) if role == 'tongue_surface' else OPEN_KEYS
            def visibility(k):
                def level(amount):
                    return ease((amount-lo)/(hi-lo))
                value = level(k[OPEN])
                if role == 'tongue_surface' and k[OPEN] == .15:
                    value = (level(.12)+level(.18))*.5
                if role == 'upper_teeth':
                    value *= 1-.93*ease(-k[FORM]/.4)
                return value
            opacity(ed,obj,{OPEN:fade_keys,FORM:FORM_KEYS},visibility)
            def surface(u,v,k):
                o,f = k[OPEN],k[FORM]
                narrow = ease(-f/.48)*ease(o/.37)
                width = 1+.16*max(f,0)-.43*narrow
                height = (.055+.945*o)*(.95+.22*narrow-.23*max(0,f))
                if role == 'upper_teeth':
                    height *= .86+.14*o
                t = .5+(u-.5)*width
                y = .27*(1-o)+height*v-.12*f*(2*u-1)**2
                if role == 'tongue_surface':
                    y += .075*(1-o)*height
                return t,y
            panel(ed,mid,'Oral'+role.replace('_',''),axis,surface,(6,1),cavity)
        if role in inner:
            # Small residual parallax in the cavity frame, subordinate to head motion.
            z = .055 if role == 'tongue_surface' else .023
            l,t,r,b = cavity
            samples = []
            for yaw in YAW:
                for pitch in PITCH:
                    ix,iy = native(spec,yaw,pitch)
                    dx = -z*(r-l)*sin(radians(yaw))
                    dy = z*(r-l)*sin(radians(pitch))
                    samples.append(({X:ix,Y:iy},lambda x,y,u=dx,v=dy:(x+u,y+v)))
            mount(ed,'Depth'+role.replace('_',''),[mid],[l,t,r-l,b-t],(2,1),samples)
        panel(ed,mid,'Offset'+role.replace('_',''),{'ParamMouthX':[-1.,0.,1.]},
              lambda u,v,k:(u+.085*k['ParamMouthX'],v),(2,1),cavity if role != 'lip_closed' else None)
    panel(ed,mesh['face'],'JawResponse',{OPEN:OPEN_KEYS,'ParamCheekPuff':[0.,1.]},
          lambda u,v,k:(u+.054*k['ParamCheekPuff']*(u-.5)*ease((v-.51)/.29),
                        v+.021*k[OPEN]*ease((v-.65)/.35)*(1-.75*(2*u-1)**2)),(6,5))


def pendulums(ed,mesh):
    # Hair movement is measured in each lock's current local frame, below static head motion.
    signals = []
    # The generator's stock Angle input duplicates roll already present in the follow cage.
    # Translate the pendulum base instead, keeping the same parameter ranges and poses.
    for channel, link, gain in [('HairFront',(12,.782,1.04,1.6),1.32),('HairBack',(21,.844,.84,1.42),1.48)]:
        length,mobility,delay,acc = link
        ed.change('physics_put', id='Physics'+channel, name='Physics'+channel, enabled=True,
                  inputs=[dict(parameter='Param'+p,weight=w,type='x',reflect=True)
                          for p,w in [('AngleX',48),('AngleZ',29),('BodyAngleX',16),('BodyAngleZ',7)]],
                  outputs=[dict(parameter='Param'+channel,vertex=1,weight=100,scale=gain)],
                  segments=[dict(length=length,mobility=mobility,delay=delay,acceleration=acc)])
        signals.append('Param'+channel)
    for i,(layer,suffix,span,lag) in enumerate([
            ('bang_l','FringeL',.045,1.02), ('bang_r','FringeR',.044,1.08),
            ('bang_c','FringeC',.059,.95), ('side_hair_l','LockL',.14,.86),
            ('side_hair_r','LockR',.14,.91), ('back hair','Rear',.043,.78)]):
        if layer not in mesh:
            continue
        axes = {}
        for lift in (False,True):
            name = ('Lift' if lift else 'Sway')+suffix
            pid = 'Param'+name
            axes[pid] = [-1.,0.,1.]
            ed.change('parameter_create',parameter_id=pid,name=name,min=-1.,max=1.,default=0.)
            weights = [('AngleY',72),('BodyAngleY',28)] if lift else [
                        ('AngleX',49),('AngleZ',29),('BodyAngleX',16),('BodyAngleZ',6)]
            ed.change('physics_put',id='Rig'+name,name='Rig'+name,enabled=True,
                      inputs=[dict(parameter='Param'+source,type='x',weight=weight,reflect=True)
                              for source,weight in weights],
                      outputs=[dict(parameter=pid,vertex=1,weight=100,scale=1.05 if lift else 1.36)],
                      segments=[dict(length=11+2*i,mobility=.80+.012*i,delay=lag,acceleration=1.5)])
            signals.append(pid)
        def lock(u,v,k):
            gain = max(0,(v-.23)/.77)**1.76
            return u-span*k['ParamSway'+suffix]*gain, v+.029*k['ParamLift'+suffix]*gain
        panel(ed,mesh[layer],'Spring'+suffix,axes,lock,(2,6))
    return signals
