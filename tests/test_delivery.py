"""Negative tests exercise metadata and boundaries. Header stubs never represent a valid rig."""
import csv
import json
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace as Args
import unittest
import zlib

from live2dkit.audit import inspect
from live2dkit.files import ROOT, PROFILES, digest, profile, read, safe, write
from live2dkit.motion import decode_stress, encode, export
from live2dkit.project import init, seal, verify
from live2dkit.reference import copy_inputs


def table(path):
    with path.open(encoding='utf-8') as fp:
        return list(csv.DictReader(fp))


class Delivery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.book = self.root/'角色 测试'
        self.book.mkdir()

    def test_unsafe_paths_and_json(self):
        for item in ['../unknown','/outside','a/b/../c','./relative','a\\b','a%2fb','a:stream',
                     'a//b','a?query','a#frag','foo.','.', '',None]:
            with self.assertRaises(ValueError,msg=item):
                safe(self.book,item)
        for text in ['{"a":1,"a":2}','[NaN]','{"a":-Infinity}','1e400']:
            path = self.book/'bad.json'
            path.write_text(text,encoding='utf-8')
            with self.assertRaises(ValueError):
                read(path)

    def test_inventory_missing_changed_unexpected(self):
        args = Args(folder=self.book,manifest=self.root/'manifest.json')
        (self.book/'one').write_bytes(b'1')
        (self.book/'two').write_bytes(b'2')
        self.assertEqual(seal(args)['files'],2)
        self.assertTrue(verify(args)['passed'])
        (self.book/'one').rename(self.book/'other')
        (self.book/'two').write_bytes(b'3')
        self.assertEqual(verify(args),dict(passed=False,matched=0,missing=['one'],changed=['two'],unexpected=['other']))
        with self.assertRaises(FileExistsError):
            seal(args)
        with self.assertRaises(ValueError):
            seal(Args(folder=self.book,manifest=self.book/'inside'))

    def test_copy_only_known_inputs_fail_before_writing(self):
        original = self.book/'approved.dat'
        original.write_bytes(b'approved')
        (self.book/'unexpected').write_bytes(b'ignored')
        lock = dict(profile='data-only',inputs={original.name:digest(original)})
        destination = copy_inputs(self.book,lock,self.root/'out')
        self.assertEqual([f.name for f in (destination/'Project').iterdir()],[original.name])
        original.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            copy_inputs(self.book,lock,self.root/'next')
        self.assertFalse((self.root/'next').exists())

    def test_blank_workspace_has_no_original_character(self):
        path = self.root/'Meadow'
        init(Args(out=path,name='Meadow'))
        spec = read(path/'character.json')
        self.assertNotIn('vectorFixture',spec)
        self.assertEqual(spec['canvas'],[None,None])
        self.assertTrue(all(v==[None,None] for v in spec['anchors'].values()))
        self.assertEqual(len(spec['layers']),29)
        self.assertEqual(len(spec['expressions']),17)
        self.assertEqual(len(table(path/'review.csv')),70)
        with self.assertRaises(ValueError):
            init(Args(out=self.root/'unused',name='../unsafe'))

    def test_serialized_motion_uses_defaults_in_inactive_frames(self):
        dest = self.book/'clip.motion3.json'
        info = export(dest,[{}, {'A':.333333333,'B':1}, {}],{'A':0,'B':.9},[])
        self.assertLess(info['max_delta'],1e-6)
        data = read(dest)
        self.assertEqual(data['Meta']['TotalSegmentCount'],4)
        self.assertEqual(data['Curves'][1]['Segments'][-1],.9)
        with self.assertRaises(ValueError):
            encode([{'hair':.1},{}],{'hair':0},['hair'])

    def test_dense_stress_roundtrip(self):
        rows = [{'A':i/4} for i in range(1681)]
        obj = encode(rows,{'A':0},[])
        self.assertEqual(decode_stress(obj),rows[:-1])
        obj['Curves'][0]['Segments'][2] = 1
        with self.assertRaises(ValueError):
            decode_stress(obj)
        with self.assertRaises(ValueError):
            decode_stress(rows[:-2])

    def graph(self):
        (self.book/'unit.moc3').write_bytes(b'MOC3'+bytes(60))
        hdr = b'IHDR'+struct.pack('>IIBBBBB',4096,4096,8,6,0,0,0)
        (self.book/'texture.png').write_bytes(b'\x89PNG\r\n\x1a\n'+struct.pack('>I',13)+hdr+
                                              struct.pack('>I',zlib.crc32(hdr)))
        write(self.book/'cdi.json',dict(Parameters=[dict(Id='A'),dict(Id='B')]))
        refs = dict(Moc='unit.moc3',Textures=['texture.png'],DisplayInfo='cdi.json')
        return refs

    def check(self,refs,strict=False):
        file = self.book/'unit.model3.json'
        file.write_text(json.dumps(dict(FileReferences=refs)),encoding='utf-8')
        return inspect(file,strict)

    def test_file_graph_is_not_a_render(self):
        refs = self.graph()
        self.assertTrue(self.check(refs)['passed'])
        self.assertFalse(self.check(refs,True)['passed'])
        refs['Textures'] *= 2
        with self.assertRaises(ValueError):
            self.check(refs)
        refs['Textures'] = ['../escape.png']
        with self.assertRaises(ValueError):
            self.check(refs)
        refs['Textures'] = ['texture.png']
        (self.book/'texture.png').write_bytes(b'not a PNG')
        with self.assertRaises(ValueError):
            self.check(refs)

    def test_unknown_expression_parameter(self):
        refs = self.graph()
        write(self.book/'x.json',dict(Parameters=[dict(Id='Unknown',Value=.1,Blend='Add')]))
        refs['Expressions'] = [dict(Name='Test',File='x.json')]
        self.assertIn('Unknown',str(self.check(refs)['errors']))

    def test_bad_physics_and_tracking_conflict(self):
        refs = self.graph()
        output = dict(Destination=dict(Id='B'),VertexIndex=3,Scale=0,Weight=99)
        settings = [dict(Id='test',Input=[dict(Source=dict(Id='A'),Weight=10)],
                         Output=[output],Vertices=[{},{}])]
        write(self.book/'p.json',dict(PhysicsSettings=settings,Meta=dict(TotalOutputCount=2)))
        refs['Physics'] = 'p.json'
        row = dict(Input='HeadX',OutputLive2D='B',InputRangeLower=0,InputRangeUpper=1,
                   OutputRangeLower=0,OutputRangeUpper=1)
        write(self.book/'unit.vtube.json',dict(ParameterSettings=[row]))
        errors = str(self.check(refs)['errors'])
        for phrase in ('pendulum vertex','ineffective physics','counts disagree','both write'):
            self.assertIn(phrase,errors)

    def test_unregistered_hotkey(self):
        refs = self.graph()
        write(self.book/'mood.json',{'Test':1})
        write(self.book/'unit.vtube.json',dict(ParameterSettings=[],Hotkeys=[
            dict(Action='ToggleExpression',File='mood.json',HotkeyID='test')]))
        self.assertIn('hotkey outside model',str(self.check(refs)['errors']))

    def test_locked_profiles_are_internally_consistent(self):
        for name in PROFILES:
            base = ROOT/'profiles'/name
            lock = profile(name)
            ref = lock['reference']
            params = {p['parameter'] for p in table(base/'parameters.csv')}
            axes = table(base/'axes.csv')
            self.assertEqual(len(params),ref['parameters'])
            self.assertEqual(len({r['object'] for r in axes}),ref['bound_objects'])
            self.assertEqual(params,{r['parameter'] for r in axes})
            self.assertEqual(len(table(base/'layers.csv')),ref['binding_layers'])
            self.assertEqual(len(table(base/'tracking.csv')),ref['tracking'])
            self.assertEqual(len(table(base/'physics.csv')),ref['physics_outputs'])
            self.assertEqual(len({r['expression'] for r in table(base/'expressions.csv')}),ref['expressions'])
            for key in ('inputs','runtime'):
                for path,sha in lock[key].items():
                    safe(self.book,path)
                    self.assertRegex(sha,'^[a-f0-9]{64}$')


if __name__=='__main__':
    unittest.main()
