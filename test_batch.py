import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import batch
from explorer import analyze, batch_reports, parse, report, ROOT

HEADER='episode,csv,camera,video\n'
RULES=batch.settings(dict(video=1,blur=1,duration=1))
OFF={k:0 for k in batch.TOGGLES}

def log(size):
    return 'timestamp,action.arm\n'+''.join(f'{i/30},0\n' for i in range(size))

class BatchTests(unittest.TestCase):
    def test_measurements_are_rescored_and_invalidated(self):
        with tempfile.TemporaryDirectory() as directory, patch('batch.decode') as decoder:
            path=Path(directory)/'left.mp4'
            path.write_bytes(b'clip')
            cache=batch.MeasurementCache()
            decoder.return_value=([0,.06,None],[(0,39)])
            a=batch.inspect(path,RULES,cache)
            b=batch.inspect(path,dict(RULES,video_gap=2,sharpness=39),cache)
            self.assertEqual([e['rule'] for e in a['events']],['video','blur'])
            self.assertFalse(b['events'])
            self.assertEqual(b['checks']['video']['status'],'unavailable')
            self.assertEqual(decoder.call_count,1)
            path.write_bytes(b'new clip')
            batch.inspect(path,RULES,cache)
            self.assertEqual(decoder.call_count,2)

    def test_cache_bounds_and_blur_upgrade(self):
        with tempfile.TemporaryDirectory() as directory, patch('batch.decode') as decoder:
            cache=batch.MeasurementCache(max_files=2,max_frames=5)
            decoder.side_effect=lambda p,blur: ([0,.03],[(1,43)] if blur else [])
            for i in range(4):
                path=Path(directory)/str(i)
                path.write_bytes(b'x')
                batch.inspect(path,dict(RULES,blur=0),cache)
            self.assertEqual((len(cache.entries),cache.frames),(2,4))
            self.assertEqual(batch.inspect(path,RULES,cache)['checks']['blur']['status'],'clear')
            self.assertEqual(decoder.call_count,5)
            self.assertEqual(cache.frames,4)
            decoder.side_effect=None
            decoder.return_value=([0]*6,[])
            path.write_bytes(b'longer')
            batch.inspect(path,dict(RULES,blur=0),cache)
            self.assertEqual(cache.frames,0)

    def test_laplacian_matches_direct_computation(self):
        import statistics
        for width,height in [(3,3),(11,13),(160,120)]:
            image=bytes((i*i+13*i)%256 for i in range(width*height))
            values=[4*image[i]-image[i-1]-image[i+1]-image[i-width]-image[i+width]
                    for i in range(width,len(image)-width) if i%width not in (0,width-1)]
            self.assertAlmostEqual(batch.laplacian(image,width),statistics.pvariance(values))

    def test_counts(self):
        files=[]
        counts=[0,1,2,3,4,8]
        for n in counts:
            files.append(f'{n}/s.csv')
            files.extend(f'{n}/camera-{i}.mp4' for i in range(n))
        entries=batch.index_files(files)
        self.assertEqual([len(e['views']) for e in entries],counts)
        self.assertFalse(any(e['errors'] for e in entries))

    def test_manifest(self):
        rows=HEADER+''.join(f'yam,data/s.csv,{name},v/{i}.mov\n' for i,name in enumerate(('left','right','top')))
        result=batch.index_files(['data/s.csv','v/0.mov','v/1.mov','v/2.mov'],rows)
        self.assertEqual([v['name'] for v in result[0]['views']],['left','right','top'])
        self.assertFalse(result[0]['errors'])

    def test_associations(self):
        for files in [['a/v.mp4'],['a/s.csv','a/t.csv'],['a/s.csv','a/top.mp4','a/Top.mov']]:
            self.assertTrue(batch.index_files(files)[0]['errors'])
        for rows in ['a,s.csv,top,missing.mp4','a,s.csv,top,../a.mp4','a,s.csv,top,v.mp4\na,s.csv,side,v.mp4',
                     'a,s.csv,top,v.mp4\nb,b.csv,side,v.mp4']:
            self.assertTrue(all(e['errors'] for e in batch.index_files(['s.csv','b.csv','v.mp4'],HEADER+rows)))
        with self.assertRaises(ValueError): batch.index_files(['f.csv'],'bad header')
        with self.assertRaises(ValueError): batch.index_files(['../s.csv'])
        with self.assertRaises(ValueError): batch.index_files([])

    def test_duration(self):
        for n,expected in [(179,1),(180,0),(360,0),(361,1)]:
            e=analyze(parse(log(n),'a'),dict(duration=1))
            self.assertEqual(len(e['findings']),expected)
            self.assertAlmostEqual(e['duration_s'],n/30)
        for invalid in [dict(minimum=8,maximum=7),dict(sharpness=-1),dict(blur=2),dict(video_gap=.5)]:
            with self.assertRaises(ValueError): batch.settings(invalid)
        e=analyze(parse('timestamp,state.x\n0,0\n0,1','dup'),dict(duration=1,timing=0))
        self.assertEqual(e['status'],'unavailable')
        self.assertIsNone(e['duration_s'])

    def test_disabled(self):
        e=analyze(parse('timestamp,state.x\n0,0\n0,100\n1,nan\n2,','bad'),OFF)
        self.assertEqual((e['status'],e['findings'],e['unavailable']),('disabled',[],[]))
        with patch('batch.decode') as decoder:
            self.assertEqual(batch.inspect(Path('absent'),batch.settings(OFF))['checks'],{})
            decoder.assert_not_called()

    def test_times_and_threshold(self):
        result=batch.assess([10,10.05,10.101,10.101,10],[(0,40),(2,39.999)],RULES)
        self.assertEqual([e['video_frame'] for e in result['events']],[2,3,4,2])
        self.assertAlmostEqual(result['events'][0]['time'],.101)
        ep=analyze(parse(log(180),'a'),RULES,[dict(name='wrist',**result)])
        self.assertEqual(ep['findings'][0]['camera'],'wrist')
        self.assertEqual(ep['findings'][0]['frame'],3)
        self.assertIn('wrist',report(ep,'text'))
        self.assertNotIn('Time gap',report(ep,'text'))

    def test_unavailable(self):
        for pts in [[],[0],[0,None,0.3]]:
            result=batch.assess(pts,[],RULES)
            self.assertTrue(all(c['status']=='unavailable' for c in result['checks'].values()))
        ep=analyze(parse(log(180),'a'),RULES)
        self.assertEqual(ep['status'],'unavailable')
        self.assertEqual(len(ep['unavailable']),2)
        with patch('batch.decode',side_effect=FileNotFoundError):
            self.assertEqual(batch.inspect(ROOT/'sample/0-side.mp4',RULES)['checks']['video']['status'],'unavailable')

    def test_scale_and_bad_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for i in range(500):
                d=root/f'episode-{i:03}'
                d.mkdir()
                (d/'data.csv').write_text('bad' if i==1 else log(180))
            statuses=[json.loads(r)['status'] for r in batch_reports(root,batch.settings(dict(duration=1)),'json')]
            self.assertEqual(statuses.count('clear'),499)
            self.assertEqual(statuses[1],'invalid')

    @unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'),'Requires local FFmpeg')
    def test_decoded_gap_blur_and_corrupt(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            clip=root/'gap.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=gray:size=160x120:rate=30:duration=1',
                            '-vf','select=not(eq(n\\,10))','-fps_mode','vfr','-c:v','libx264',str(clip)],check=True)
            result=batch.inspect(clip,RULES)
            self.assertEqual(result['checks']['video']['intervals'],28)
            self.assertEqual([e['rule'] for e in result['events']],['video']+['blur']*5)
            self.assertAlmostEqual(result['events'][0]['time'],11/30,places=5)
            clip.write_bytes(b'invalid media')
            self.assertEqual(batch.inspect(clip,RULES)['checks']['blur']['status'],'unavailable')
            real=batch.inspect(ROOT/'sample/0-side.mp4',RULES)
            self.assertEqual(real['checks']['video']['intervals'],302)
            self.assertEqual(len(real['checks']['blur']['samples']),5)

if __name__=='__main__':
    unittest.main()
