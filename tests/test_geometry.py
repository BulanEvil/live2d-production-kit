import copy
import csv
from itertools import product
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from live2dkit.files import ROOT, read
from live2dkit.geometry import (PITCH, YAW, jacobian, limit, make_grid, max_up, native, plan, point, validate)
from live2dkit.retarget import calibrate
from live2dkit.warp import translations

EXAMPLE = ROOT/'examples/Sprig.json'


def tracks():
    rest = dict(eyeL=[50,90],eyeR=[150,90],nose=[100,130],mouth=[100,150],
                chin=[100,190],collar=[100,230])
    deltas = {}
    for x,y in product(YAW,PITCH):
        row = {name:[x*2,-y*3,x/2] for name in rest}
        row['collar'] = [x/2,-y/2,0]
        deltas[f'{x}_{y}'] = row
    return dict(scale=[2,3],rest=rest,deltas=deltas)


class Geometry(unittest.TestCase):
    def setUp(self):
        self.spec = validate(read(EXAMPLE))

    def test_pose_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)/'new'
            args = SimpleNamespace(spec=EXAMPLE,out=out)
            data = plan(args)
            self.assertEqual((data['poses'],data['nine'],data['tracks']),(35,9,245))
            poses = read(out/'poses.json')
            self.assertEqual(len({(p['ParamAngleX'],p['ParamAngleY']) for p in poses}),35)
            with (out/'tracks.csv').open(encoding='utf-8') as f:
                neutral = [r for r in csv.DictReader(f) if r['yaw']==r['pitch']=='0']
            self.assertEqual(len(neutral),7)
            self.assertTrue(all(float(a[k])==0 for a in neutral for k in ('dx','dy')))
            with self.assertRaises(FileExistsError):
                plan(args)

    def test_wrong_side_and_duplicate_mount(self):
        for key,value in [('yawKeys',[0,12,12,30]),('pitchKeys',[0,15,31]),('canvas',[None,None]),
                          ('mounts',self.spec['mounts']*2),('cameras',{'face':[0,0,-1]})]:
            with self.assertRaises(ValueError):
                validate({**self.spec,key:value})
        self.spec['anchors']['eyeScreenRight'] = [300,400]
        with self.assertRaises(ValueError):
            validate(self.spec)

    def test_rest_and_horizontal(self):
        for m in self.spec['mounts']:
            self.assertEqual(point(self.spec,m['field'],390,436,0,0),(390,436))
        for x in YAW:
            self.assertAlmostEqual(point(self.spec,'orbit',390,436,x,0)[1],436)
        self.assertEqual(native(self.spec,-25,18),(-20.833333,30))
        self.assertEqual(native({**self.spec,'yawKeys':[0,12.6,21,30]},25,9),(21,15))

    def test_limit(self):
        for x,up in [(0,18),(9,18),(14.5,14),(20,10),(25,10)]:
            self.assertEqual(max_up(-x),up)
            self.assertEqual(limit(x,36),(x,up))
            self.assertEqual(limit(-x,-18),(-x,-18))
        self.assertEqual(limit(-36,18),(-25,10))
        self.assertEqual(limit(-36,18,False),(-36,18))
        self.assertTrue(all(max_up(i/10)>=max_up((i+1)/10) for i in range(360)))

    def test_grid_fold(self):
        q = make_grid([0,0,2,2],(2,2))
        self.assertEqual(jacobian(q,2,2,1),1.)
        q[4] = (-1,1)
        self.assertLess(jacobian(q,2,2,1),0)
        q[4] = (1,math.nan)
        with self.assertRaises(ValueError):
            jacobian(q,2,2,1)

    def test_relative_edits_use_current_bounds(self):
        current = make_grid([5,20,110,90],(8,6))
        goal = [(x*1.2-3,y*(1+x/500)+1) for x,y in current]
        steps = list(translations(current,goal))
        self.assertGreater(len(steps),2)
        for ops in steps:
            self.assertLessEqual(len(ops),16)
            w,h = [max(col)-min(col) for col in zip(*current)]
            for op in ops:
                u,v = op['delta']
                for i in op.get('selection',{}).get('indices',range(len(current))):
                    x,y = current[i]
                    current[i] = x+w*u,y+h*v
        for p,q in zip(goal,current):
            self.assertLess(math.dist(p,q),.00001)

    def test_transfer_subtracts_collar(self):
        data = tracks()
        adjusted, table, (kx,ky) = calibrate(self.spec,data,1.)
        self.assertEqual(len(table),35)
        self.assertAlmostEqual(kx,206/200)
        self.assertAlmostEqual(ky,194/300)
        for x,y in product(YAW,PITCH):
            ax,ay = self.spec['anchors']['nose']
            ux,uy = point(adjusted,'nose',ax,ay,x,y)
            self.assertAlmostEqual(ux-ax,1.5*x*kx,4)
            self.assertAlmostEqual(uy-ay,-2.5*y*ky,4)
        with self.assertRaises(ValueError):
            calibrate(adjusted,data,.5)

    def test_transfer_refuses_corrupt_tracks(self):
        for key in ('0_0','36_-18'):
            data = copy.deepcopy(tracks())
            if key=='0_0':
                data['deltas'][key]['nose'][0] = 1
            else:
                data['deltas'][key].pop('mouth')
            with self.assertRaises(ValueError):
                calibrate(self.spec,data,.35)
        with self.assertRaises(ValueError):
            calibrate(self.spec,tracks(),1.1)


if __name__=='__main__':
    unittest.main()
