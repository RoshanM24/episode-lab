"""Regression checks that also work without the full local dataset."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import explorer
from privacy import redact


class ReleaseTests(unittest.TestCase):
    def test_missing_assets(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(explorer,'ROOT',Path(tmp).resolve()):
            self.assertEqual(explorer.demonstration(),dict(video=False,poster=False))
            self.assertEqual([e['origin'] for e in explorer.library()],['Synthetic']*4)
            (Path(tmp)/'static').mkdir()
            (Path(tmp)/'static/robot-poster.jpg').touch()
            self.assertEqual(explorer.demonstration(),dict(video=False,poster=True))

    def test_public_routes(self):
        self.assertNotIn('/static/.env',explorer.PUBLIC_FILES)
        self.assertNotIn('/sample/notes.txt',explorer.PUBLIC_FILES)
        self.assertIn('/static/home.html',explorer.PUBLIC_FILES)
        page=(explorer.ROOT/'static/home.html').read_text()
        self.assertEqual(page.count('<video '),1)
        self.assertIn('href="/workspace">Analyze your data',page)
        self.assertIn('prefers-reduced-motion',(explorer.ROOT/'static/home.js').read_text())

    def test_home_clip_and_poster(self):
        import hashlib
        for path, expected in (
            ('sample/0-side.mp4','4875522d6ebccb9b9136d71bea0f7fb5d4c4bc26e82542c7844f956e79e147f6'),
            ('static/robot-poster.jpg','2b7decd97d403b074d24dd8442a2c197145d41ea6cd36aa0c7067fa09615205a')
        ):
            content=(explorer.ROOT/path).read_bytes()
            self.assertEqual(hashlib.sha256(content).hexdigest(),expected)
            self.assertIn(b'Modified by Episode Lab',content)
            self.assertIn(b'Apache-2.0',content)

    def test_no_credential_values_in_reports(self):
        marker='not-a-real-value'
        ep=explorer.analyze(explorer.parse('timestamp,state.x\n0,2\n0.033,3','review'),{})
        ep['annotation']=dict(notes='api_key='+marker, password=marker, status='Keep')
        for fmt in ('text','json'):
            text=explorer.report(ep,fmt)
            self.assertNotIn(marker,text)
            self.assertIn('Keep',text)
            self.assertIn('[redacted]',text)
        self.assertIn(marker,ep['annotation']['notes'])
        summary={'items':['https://example.invalid/a?X-Amz-Signature='+marker,
                          'Bearer '+marker,{'AWS_SESSION_TOKEN':marker}]}
        self.assertNotIn(marker,json.dumps(redact(summary)))

    def test_sample_manifest_and_credits(self):
        root = explorer.ROOT/'sample'
        entries = explorer.batch.folder(root)
        self.assertEqual(len(entries), 4)
        for i, frames in enumerate([303,266,230,183]):
            episode = explorer.read_entry(root, entries[i], i)
            self.assertEqual(episode['frames'], frames)
            self.assertEqual(episode['names'], ['top','side'])
            for view in entries[i]['views']:
                content = (root/view['path']).read_bytes()
                self.assertIn(b'Modified by Episode Lab', content)
                self.assertIn(b'Apache-2.0', content)

    def test_metric_names_and_sensitive_notes(self):
        episode = explorer.parse('timestamp,action.token,pred.token\n0,1,2\n1,2,1','example')
        report = explorer.analyze(episode, {})
        report['annotation'] = {'notes':'client_secret=example-marker\nprivate_key=example-marker'}
        exported = explorer.report(report, 'json')
        self.assertEqual(json.loads(exported)['evaluation']['token']['mae'], 1)
        self.assertNotIn('example-marker', exported)
        self.assertNotIn('example-marker', explorer.report(report,'text'))

    def test_demo_expectations(self):
        rows = list(explorer.batch_reports(explorer.ROOT/'demo',explorer.DEFAULT,'json'))
        clean,review = map(json.loads, rows)
        self.assertEqual(clean['status'], 'clear')
        self.assertEqual([f['frame'] for f in review['findings']], [40,90,105,106])
        self.assertAlmostEqual(review['duration_s'], 7.1, places=5)

    def test_camera_replacement_changes_review_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode = root/'example'
            episode.mkdir()
            (episode/'signals.csv').write_text('timestamp,state.x\n0,1')
            clip = episode/'side.mp4'
            clip.write_bytes(b'first')
            entry = explorer.batch.folder(root)[0]
            original = explorer.read_entry(root, entry, 0)['id']
            clip.write_bytes(b'replacement')
            self.assertNotEqual(original, explorer.read_entry(root, entry, 0)['id'])
