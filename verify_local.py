"""Build 50 offline test cases using a verified, locally cached LeRobot side shard."""
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess

SOURCE = '3b0f30282b21764fad29d46f4133e66e303dfcb95803510c790ca53dfd2bfe50'


def build(source, output):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE:
        raise ValueError('Expected the cached side shard described in sample/NOTICE.md')
    output.mkdir()
    boundaries = [11939*i//50 for i in range(51)]
    subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-an',
        '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '3',
        '-force_key_frames', ','.join(str(i/30) for i in boundaries[1:-1]),
        '-f', 'segment', '-segment_frames', ','.join(map(str,boundaries[1:-1])),
        '-reset_timestamps', '1', str(output/'side-%02d.mp4')
    ], check=True)
    for i, start in enumerate(boundaries[:-1]):
        folder = output/f'window-{i:02}'
        folder.mkdir()
        clip = folder/'side.mp4'
        (output/f'side-{i:02}.mp4').rename(clip)
        size = boundaries[i+1]-start
        frames = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
            'stream=nb_frames', '-of', 'csv=p=0', str(clip)])
        if int(frames) != size:
            raise ValueError(f'Unexpected frame count in {folder.name}')
        with (folder/'signals.csv').open('w', newline='') as fp:
            writer = csv.writer(fp)
            writer.writerow(['timestamp','action.arm','state.arm','pred.arm'])
            for j in range(size):
                t = j/30
                if i%5 == 1 and j >= 90:
                    t += .1
                if i%5 == 2 and j == 90:
                    t = 89/30
                action = 12 if i%5 == 3 and j == 100 else 0
                state = '' if i%5 == 4 and j == 60 else 0
                writer.writerow([t,action,state,0])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    build(args.source, args.output)
