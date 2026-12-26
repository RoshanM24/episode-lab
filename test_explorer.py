import csv
import io
import json
import math
import subprocess
import sys
import unittest
from baseline import persistence
from explorer import ROOT, parse, analyze, report, library, load_csv

class Tests(unittest.TestCase):
    def run_data(self,rows,**rules):
        return analyze(parse('timestamp,action.x,pred.x\n'+rows,'fixture'),rules)

    def test_mixed_missing(self):
        result=self.run_data('0,,1\n,NaN,inf\n0.1,12,-Infinity')
        self.assertEqual([f['kind'] for f in result['findings']],
                         ['Missing value']*2+['Non-finite value']*3)
        self.assertIsNone(result['pooled']['mae'])
        self.assertEqual(result['pooled']['excluded'],3)
        json.dumps(result,allow_nan=False)

    def test_suppression_does_not_change_metrics(self):
        result=self.run_data('0,,inf',missing=0,nonfinite=0)
        self.assertFalse(result['findings'])
        self.assertEqual(result['pooled']['excluded'],1)

    def test_metrics(self):
        result=self.run_data('0,1,3\n0.033,5,2\n0.066,7,')
        self.assertEqual(result['pooled'],dict(pairs=2,excluded=1,mae=2.5,rmse=math.sqrt(6.5)))

    def test_timing_precedence(self):
        r=self.run_data('0,1,0\n0,1,0\n-1,1,0\n0,1,0\n0.05,1,0')
        self.assertEqual([f['kind'] for f in r['findings']],
                         ['Duplicate time','Reversed time','Time gap','Timing jitter'])
        for f in r['findings']:
            self.assertTrue(f['threshold'] and f['evidence'] and f['limitation'])

    def test_bounds(self):
        self.assertFalse(self.run_data('0,0,0\n0.1,6,0\n0.2,0,0\n0.3,0,0',fps=10,jitter=0)['findings'])
        self.assertEqual(self.run_data('0,0,0\n0.0001,0,0',epsilon=.2)['findings'][0]['kind'],'Duplicate time')
        self.assertEqual(self.run_data('0,0,0\n0.033,6.01,0')['findings'][0]['frame'],1)

    def test_invalid(self):
        for bad in ['', 'timestamp,state.x', 'timestamp,pred.x\n0,1','timestamp,state.x,state.x\n0,0,0',
                    'timestamp,state.x\n0,bad','timestamp,state.x\n0,1,2','state.x\n0']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(bad,'test')
        for rules in [dict(fps=0),dict(step=-1),dict(gap=.5),dict(jitter=math.nan),dict(epsilon=50)]:
            with self.assertRaises(ValueError):
                self.run_data('0,0,0',**rules)

    def test_short_row(self):
        self.assertEqual(self.run_data('0,1')['findings'][0]['signal'],'pred.x')

    @unittest.skipUnless((ROOT/'sample/3.csv').exists(),'Local LeRobot collection absent')
    def test_library(self):
        eps=list(library())
        self.assertEqual(sum(e['frames'] for e in eps[:4]),982)
        for e in eps[:4]:
            self.assertEqual(len(e['cameras']),2)
            for v in e['cameras']:
                self.assertGreater((ROOT/v[1:]).stat().st_size,10000)
        self.assertFalse(analyze(eps[-1],{})['findings'])
        self.assertTrue(all(analyze(e,{})['findings'] for e in eps[4:-1]))
        self.assertEqual(load_csv(ROOT/'sample/0.csv')['license'],'Apache-2.0')

    @unittest.skipUnless((ROOT/'sample/0.csv').exists(),'Local CSV absent')
    def test_baseline(self):
        buf=io.StringIO()
        with open(ROOT/'sample/0.csv') as f:
            csv.writer(buf).writerows(persistence(csv.reader(f)))
        e=analyze(parse(buf.getvalue(),'lag'),{})
        self.assertEqual(e['pooled']['pairs'],302*6)
        self.assertEqual(e['pooled']['excluded'],6)
        self.assertIn('RMSE',report(e,'text'))
        self.assertEqual(json.loads(report(e,'json'))['pooled'],e['pooled'])

    @unittest.skipUnless((ROOT/'sample/0.csv').exists(),'Local CSV absent')
    def test_cli(self):
        r=subprocess.check_output([sys.executable,ROOT/'explorer.py','check',ROOT/'sample/0.csv','--format','json'])
        self.assertEqual([f['frame'] for f in json.loads(r)[0]['findings']],[99,100])
