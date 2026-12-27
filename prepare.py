"""Convert cached public rows and camera shards into the offline sample."""
import csv, json, subprocess, sys
from pathlib import Path

root = Path(sys.argv[1])
names = 'shoulder_pan shoulder_lift elbow_flex wrist_flex wrist_roll gripper'.split()
rows = [item['row'] for i in range(0,1000,100)
        for item in json.loads((root/f'{i}.json').read_text())['rows']]
for e, size in enumerate([303,266,230,183]):
    frames = [r for r in rows if r['episode_index']==e]
    assert len(frames)==size
    start = frames[0]['index']
    with open(f'sample/{e}.csv','w') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['timestamp']+[p+n for p in ('action.','state.') for n in names])
        for j,r in enumerate(frames):
            assert r['index']==start+j and r['frame_index']==j and r['task_index']==0
            writer.writerow([r['timestamp']]+r['action']+r['observation.state'])
    for k in ('action','observation.state'):
        print(e,k, sorted([round(abs(a-b),2) for x,y in zip(frames,frames[1:]) for a,b in zip(x[k],y[k])],reverse=True)[:8])
    for v in ('up','side'):
        comment = (f'LeRobot lerobot/svla_so101_pickplace Apache-2.0. Modified by Episode Lab: '
                   f'{v} frames {start}-{start+size-1}, timestamps reset, AV1 to H.264. '
                   'See sample/NOTICE.md and sample/LICENSE.')
        metadata = [] if e == 0 and v == 'side' else ['-metadata','comment='+comment]
        subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(root/f'{v}.mp4'),'-vf',f'trim=start_frame={start}:end_frame={start+size},setpts=PTS-STARTPTS','-frames:v',str(size),'-c:v','libx264','-g','15','-crf','21',*metadata,'-movflags','+faststart',f'sample/{e}-{v}.mp4'],check=True)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-ss','2','-i',f'sample/{e}-side.mp4','-frames:v','1','-s','128x96',f'sample/{e}.jpg'],check=True)

if not Path('sample/manifest.csv').exists():
    with open('sample/manifest.csv', 'x', newline='') as manifest:
        writer = csv.writer(manifest, lineterminator='\n')
        writer.writerow(['episode','csv','camera','video'])
        for i in range(4):
            for camera, key in [('top','up'),('side','side')]:
                writer.writerow([f'SO101-{i:03}',f'{i}.csv',camera,f'{i}-{key}.mp4'])
