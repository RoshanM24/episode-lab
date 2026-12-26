"""No network, AWS SDK or credentials required."""
import io
import json
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import batch
import explorer
import s3_import as s3


class MockFailure(Exception):
    def __init__(self, code):
        super().__init__('sensitive diagnostic that must not reach the UI')
        self.response = {'Error': {'Code': code}}


class Reader:
    """Expose only the two S3 operations the implementation may use."""
    def __init__(self, data):
        self.data = data
        self.calls = []
        self.failure = None
        self.list_failure = None
        self.truncate = False

    def get_paginator(self, method):
        assert method == 'list_objects_v2'
        return self

    def paginate(self, **kw):
        assert kw == dict(Bucket='test-bucket', Prefix='runs/')
        if self.list_failure:
            raise MockFailure(self.list_failure)
        yield {}
        for key, value in self.data.items():
            yield {'Contents': [dict(Key='runs/'+key, Size=len(value), ETag='"test"')]}

    def get_object(self, *, Bucket, Key, IfMatch, Range=None):
        assert Bucket == 'test-bucket' and Key.startswith('runs/') and IfMatch == '"test"'
        self.calls.append((Key, Range))
        if self.failure:
            raise MockFailure(self.failure)
        value = self.data[Key[5:]]
        if Range:
            first,last = map(int,Range[6:].split('-'))
            value = value[first:last+1]
        self.body = io.BytesIO(value[:-1] if self.truncate else value)
        return dict(Body=self.body,ContentLength=len(value))


class S3Tests(unittest.TestCase):
    def setUp(self):
        self.csv = b'timestamp,action.x,pred.x\n0,1,1\n0.033,2,2\n'
        self.reader = Reader({'a/s.csv':self.csv, 'a/top.mp4':b'0123456789', 'b/s.csv':self.csv})

    def source(self):
        return s3.Collection(self.reader,'test-bucket','runs')

    def test_paginated_lazy_association_and_scoped_ids(self):
        src = self.source()
        self.assertEqual(len(src.entries),2)
        self.assertEqual(self.reader.calls,[])
        first,second = [explorer.read_entry(src,e,i,'test') for i,e in enumerate(src.entries)]
        self.assertNotEqual(first['id'],second['id'])
        self.assertEqual(first['names'],['top'])
        self.assertEqual(first['cameras'],['/recording/test/0/0'])
        self.assertEqual(second['names'],[])
        views=explorer.probe_entry(src,src.entries[0],batch.DEFAULT)
        self.assertEqual(self.reader.calls,[('runs/a/s.csv',None),('runs/b/s.csv',None)])
        result=explorer.analyze(first,batch.DEFAULT,views)
        self.assertEqual(result['pooled']['mae'],0)
        self.assertEqual(result['status'],'clear')

    def test_manifest_and_range(self):
        self.reader.data['manifest.csv']=b'episode,csv,camera,video\nrun,a/s.csv,overhead,a/top.mp4\n'
        src=self.source()
        self.assertEqual(src.entries[0]['views'][0]['name'],'overhead')
        self.assertEqual(self.reader.calls,[('runs/manifest.csv',None)])
        with src.stream('a/top.mp4',(2,5)) as blocks:
            self.assertEqual(b''.join(blocks),b'2345')
        self.assertTrue(self.reader.body.closed)
        self.assertEqual(self.reader.calls[-1],('runs/a/top.mp4','bytes=2-5'))

    def test_invalid_locations_are_rejected(self):
        for bucket,prefix in [('http://example','runs'),('test-bucket',''),('127.0.0.1','runs'),
                              ('test-bucket','/runs'),('test-bucket','runs/../x'),
                              ('test-bucket','runs?token=x'),('test-bucket','runs//')]:
            with self.subTest(prefix=prefix), self.assertRaises(s3.SourceError):
                s3.location(bucket,prefix)
        self.reader.data['../bad.csv']=self.csv
        with self.assertRaises(s3.SourceError):
            self.source()

    def test_manifest_escape_is_invalid_without_fetch(self):
        self.reader.data['manifest.csv']=b'episode,csv,camera,video\nbad,../other.csv,left,../../v.mp4\n'
        src=self.source()
        reports=list(explorer.batch_reports(src,batch.DEFAULT,'json'))
        self.assertEqual(json.loads(reports[0])['status'],'invalid')
        self.assertEqual(len(self.reader.calls),1)

    def test_failures_are_sanitized_and_not_passes(self):
        src=self.source()
        self.reader.failure='AccessDenied'
        cfg=dict(batch.DEFAULT,video=1,blur=1)
        result=src.measure(src.entries[0]['views'][0],cfg)
        self.assertTrue(all(r['status']=='unavailable' for r in result['checks'].values()))
        self.assertIn('denied',str(result))
        self.assertNotIn('sensitive',str(result))
        self.reader.failure='PreconditionFailed'
        with self.assertRaisesRegex(s3.SourceError,'changed'):
            src.text('a/s.csv')
        self.reader.list_failure='NoSuchBucket'
        with self.assertRaisesRegex(s3.SourceError,'Bucket not found'):
            self.source()

    def test_limits_and_truncated_body(self):
        src=self.source()
        self.reader.truncate=True
        with self.assertRaisesRegex(s3.SourceError,'Incomplete'):
            src.text('a/s.csv')
        self.assertTrue(self.reader.body.closed)
        with patch.object(s3,'MAX_OBJECTS',2), self.assertRaisesRegex(s3.SourceError,'Too many'):
            self.source()
        with patch.object(s3,'MAX_TEXT',1), self.assertRaisesRegex(s3.SourceError,'12 MB'):
            src.text('a/s.csv')
        with patch.object(batch,'MAX_VIDEO',1):
            r=src.measure(src.entries[0]['views'][0],dict(batch.DEFAULT,video=1))
            self.assertEqual(r['checks']['video']['status'],'unavailable')
        self.assertEqual(len(self.reader.calls),1)

    @unittest.skipUnless((explorer.ROOT/'sample/manifest.csv').exists(),'Local LeRobot collection absent')
    def test_fixture_cli_offline(self):
        cmd=[sys.executable,explorer.ROOT/'explorer.py','check','--s3','fixture','episodes',
             '--s3-fixture',explorer.ROOT/'sample','--format','json']
        rows=json.loads(subprocess.check_output(cmd))
        self.assertEqual([len(e['findings']) for e in rows],[2,9,7,30])
        self.assertTrue(all(e['origin']=='S3 fixture' for e in rows))

    def test_sdk_absent(self):
        with patch.dict(sys.modules,{'boto3':None}),self.assertRaisesRegex(s3.SourceError,'requires boto3'):
            s3.aws_client()

    @unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'),'Local FFmpeg required')
    def test_camera_stream_decoded_and_removed(self):
        self.reader.data['a/top.mp4']=(explorer.ROOT/'sample/0-side.mp4').read_bytes()
        src=self.source()
        original=batch.inspect
        with patch.object(batch,'inspect',wraps=original) as decoder:
            r=src.measure(src.entries[0]['views'][0],dict(batch.DEFAULT,video=1,blur=1))
        self.assertFalse(decoder.call_args.args[0].exists())
        self.assertEqual(r['checks']['video']['intervals'],302)
        self.assertEqual(len(r['checks']['blur']['samples']),5)
