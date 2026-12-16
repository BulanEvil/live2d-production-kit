"""Linear 60 Hz input motion. No physics output is ever baked into a driver."""
from math import isfinite
from .files import read, reject, write


def decode_stress(data):
    """Accept only dense, uniformly sampled parameter curves. Do not guess interpolation."""
    if isinstance(data,list):
        if len(data)!=1680 or any(not isinstance(r,dict) for r in data):
            reject('expected 1680 native parameter dictionaries')
        return data
    meta = data['Meta']
    if meta['Fps']!=60 or meta['Duration']!=28 or not data['Curves'] or len(data['Curves'])!=meta['CurveCount']:
        reject('expected 28 s, 60 Hz dense input motion')
    samples = [{} for _ in range(1680)]
    for curve in data['Curves']:
        vals,name = curve['Segments'],curve['Id']
        if curve['Target']!='Parameter' or name in samples[0] or len(vals)!=5042 or any(vals[2::3]):
            reject('require unique, linear 60 Hz parameter samples')
        for i in range(1681):
            t,v = vals[3*i:3*i+2]
            if abs(t-i/60)>1.e-6 or not isfinite(v):
                reject('invalid motion point')
            if i < 1680:
                samples[i][name] = v
    return samples


def encode(samples, defaults, outputs, fps=60):
    if len(samples) < 2 or fps <= 0:
        reject('expected frames plus closing sample and a positive frame rate')
    used = sorted(set().union(*(s.keys() for s in samples)) & defaults.keys())
    if not used or set(outputs).intersection(used):
        reject('empty motion or physics output used by driver')
    n = len(samples)-1
    def quantize(value):
        if not isfinite(value):
            reject('non-finite motion value')
        return round(value,8)
    curves = []
    for name in used:
        segments = [0,quantize(samples[0].get(name,defaults[name]))]
        for i,row in enumerate(samples[1:],start=1):
            segments.extend([0,quantize(i/fps),quantize(row.get(name,defaults[name]))])
        curves.append(dict(Target='Parameter',Id=name,Segments=segments))
    meta = dict(Duration=n/fps,Fps=fps,Loop=False,AreBeziersRestricted=True,CurveCount=len(used),
                TotalSegmentCount=len(used)*n,TotalPointCount=len(used)*(n+1),
                UserDataCount=0,TotalUserDataSize=0)
    return dict(Version=3,Meta=meta,Curves=curves,UserData=[])


def export(path, samples, defaults, outputs):
    write(path,encode(samples,defaults,outputs))
    result = read(path)
    worst = 0.
    for curve in result['Curves']:
        key, values = curve['Id'], curve['Segments']
        if len(values)!=2+3*(len(samples)-1) or any(values[2::3]):
            reject('unexpected motion segment')
        for i,row in enumerate(samples):
            t,x = values[i*3:i*3+2]
            worst = max(worst,abs(t-i/60),abs(row.get(key,defaults[key])-x))
    if worst>1.e-6:
        reject('motion differs from source')
    return dict(file=path.name,curves=len(result['Curves']),samples=len(samples),max_delta=worst,
                scope='linear parameter serialization including closing sample. Host playback untested')
