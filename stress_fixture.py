"""Reproduce the synthetic scan fixture in a new directory, using local FFmpeg."""
import argparse
import math
from pathlib import Path
import shutil
import subprocess
import tempfile


def build(dest):
    # Never merge test files into an existing collection.
    dest.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        def encode(name, *args):
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', *args,
                            str(root / (name + '.mp4'))], check=True)
        encode('normal', '-f', 'lavfi', '-i', 'testsrc2=s=160x120:r=30:d=6',
               '-c:v', 'libx264', '-crf', '28', '-preset', 'veryfast')
        encode('flat', '-f', 'lavfi', '-i', 'color=gray:s=160x120:r=30:d=6',
               '-c:v', 'libx264')
        encode('gap', '-i', str(root / 'normal.mp4'), '-vf', r'select=not(eq(n\,90))',
               '-fps_mode', 'vfr', '-c:v', 'libx264')
        for i in range(500):
            episode = dest / f'run-{i:03}'
            episode.mkdir()
            with (episode / 'signals.csv').open('w') as signals:
                print('timestamp,action.arm,state.arm,pred.arm', file=signals)
                for j in range(180):
                    t = j / 30
                    arm = math.sin(t)
                    print(t, arm, arm - .1, arm + .1, sep=',', file=signals)
            for view in ['left', 'right', 'top', 'wrist'][:3 + i % 2]:
                clip = 'normal'
                if view == 'top' and i % 10 == 0:
                    clip = 'flat'
                elif view == 'left' and i % 10 == 1:
                    clip = 'gap'
                shutil.copyfile(root / (clip + '.mp4'), episode / (view + '.mp4'))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('dest', type=Path, help='new directory, approximately 150 MiB')
    build(cli.parse_args().dest)
