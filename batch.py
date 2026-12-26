"""Folder indexing and bounded, offline camera checks."""
from array import array
from collections import OrderedDict
import csv
import io
import json
import math
import subprocess
import threading
from pathlib import Path, PurePosixPath

VIDEO={'.mp4','.mov','.m4v','.webm','.mkv','.avi','.mpeg','.mpg','.wmv','.ts','.m2ts','.h264','.hevc','.flv','.ogv'}
MAX_VIDEO=2*1024**3
SLOTS=threading.BoundedSemaphore(3)
TOGGLES=dict(missing=1,nonfinite=1,timing=1,jumps=1,duration=0,video=0,blur=0)
DEFAULT=dict(fps=30,jitter=25,gap=2,step=6,epsilon=0,minimum=6,maximum=12,
             sharpness=40,video_gap=1.5,**TOGGLES)

def settings(rules):
    cfg={k:float(rules.get(k,v)) for k,v in DEFAULT.items()}
    if any(not math.isfinite(v) or not 0<=v<=1e12 for v in cfg.values()):
        raise ValueError('Use finite nonnegative thresholds.')
    if any(cfg[k] not in (0,1) for k in TOGGLES):
        raise ValueError('Rule switches must be zero or one.')
    if not .001<=cfg['fps']<=10000 or cfg['epsilon']>=1000/cfg['fps']:
        raise ValueError('Expected FPS 0.001–10000 and duplicate tolerance below one period.')
    if min(cfg['gap'],cfg['video_gap'])<1:
        raise ValueError('Gap factors must be at least one.')
    if cfg['minimum']>cfg['maximum']:
        raise ValueError('Minimum duration exceeds maximum.')
    return cfg

def safe(path):
    return bool(path and not path.startswith('/') and '\\' not in path and ':' not in path
                and not any(p in ('','.','..') for p in path.split('/')))

def index_files(paths,manifest=None):
    """Never interpret a browser path as a local server path."""
    files=set(paths)
    if len(files)!=len(paths) or not all(safe(p) for p in files):
        raise ValueError('Duplicate or unsafe file path.')
    entries={}
    owners={}
    def entry(title):
        return entries.setdefault(title,dict(title=title,csv='',views=[],errors=[]))
    def link(e,path):
        if not safe(path) or path not in files:
            e['errors'].append('Missing or unsafe path: '+path)
        elif path in owners and owners[path] is not e:
            for item in (owners[path],e):
                item['errors'].append('File reused between episodes: '+path)
        else:
            owners[path]=e
    signal_only=set()
    def attach(title,path,name,video):
        e=entry(title)
        if not e['csv']:
            e['csv']=path
            link(e,path)
            if not path.lower().endswith('.csv') or path=='manifest.csv':
                e['errors'].append('Expected an episode CSV.')
        elif path!=e['csv']:
            e['errors'].append('Multiple CSVs for '+title)
        if manifest is not None and (title in signal_only or (not name and not video and e['views'])):
            e['errors'].append('Repeated or conflicting signals-only entry.')
        if not name and not video:
            signal_only.add(title)
            return
        link(e,video)
        if not name or len(name)>100 or any(name.casefold()==v['name'].casefold() or video==v['path'] for v in e['views']):
            e['errors'].append('Empty, too long or repeated camera name or file: '+name)
        if PurePosixPath(video).suffix.lower() not in VIDEO:
            e['errors'].append('Unsupported video extension: '+video)
        e['views'].append(dict(name=name,path=video))
    if manifest is not None:
        reader=csv.reader(io.StringIO(manifest.lstrip('\ufeff')),strict=True)
        if next(reader,[])!=['episode','csv','camera','video']:
            raise ValueError('Expected manifest.csv header episode,csv,camera,video')
        for i,row in enumerate(reader,2):
            if len(row)!=4 or not row[0].strip():
                raise ValueError(f'Malformed manifest row {i}')
            attach(*(s.strip() for s in row))
    else:
        for p in sorted(files):
            parts=p.split('/')
            if any(x.startswith('.') for x in parts): continue
            if len(parts)!=2:
                raise ValueError('Expected episode/file paths, or provide manifest.csv. Unexpected '+p)
            title,leaf=parts
            e=entry(title)
            if leaf.lower().endswith('.csv'):
                attach(title,p,'','')
            else:
                name=PurePosixPath(leaf).stem.strip()
                if not name or len(name)>100 or any(name.casefold()==v['name'].casefold() for v in e['views']):
                    e['errors'].append('Repeated or empty camera name: '+name)
                if PurePosixPath(leaf).suffix.lower() not in VIDEO:
                    e['errors'].append('Unsupported file: '+leaf)
                e['views'].append(dict(name=name,path=p))
    if not entries: raise ValueError('No episodes found.')
    for e in entries.values():
        if not e['csv']: e['errors'].append('Missing episode CSV.')
    return list(entries.values())

def folder(root):
    if not root.is_dir(): raise ValueError('Expected a batch directory.')
    paths=[]
    for f in root.rglob('*'):
        if f.is_symlink(): raise ValueError('Symlink not allowed: '+str(f))
        if f.is_file(): paths.append(f.relative_to(root).as_posix())
    manifest=(root/'manifest.csv').read_text(encoding='utf8') if 'manifest.csv' in paths else None
    return index_files(paths,manifest)

def laplacian(image,w=160):
    # Four-neighbour discrete Laplacian, population variance, ignoring edges.
    total=squares=0
    # Slice a row at a time. zip iterates bytes without indexing five pixels
    # or testing a row boundary inside the inner loop.
    for i in range(w+1,len(image)-w,w):
        end=i+w-2
        for center,up,down,left,right in zip(image[i:end],image[i-w:end-w],
                image[i+w:end+w],image[i-1:end-1],image[i+1:end+1]):
            x=4*center-up-down-left-right
            total+=x
            squares+=x*x
    count=(w-2)*(len(image)//w-2)
    return squares/count-(total/count)**2

def decode(path,blur):
    common=['-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska,webm','-threads','1']
    def run(cmd):
        proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
        if proc.returncode or proc.stderr:
            raise ValueError('Unsupported or corrupt video, or decoding errors.')
        return proc.stdout
    frames=json.loads(run(['ffprobe',*common,'-select_streams','v:0','-read_intervals','%+#20002',
                     '-show_entries','frame=pts_time','-of','json',str(path)] )).get('frames',[])
    if not frames or len(frames)>20000:
        raise ValueError('No decoded frames or over 20,000 frames.')
    pts=[]
    for f in frames:
        try:
            value=float(f.get('pts_time','nan'))
            pts.append(value if math.isfinite(value) else None)
        except (TypeError,ValueError):
            pts.append(None)
    scores=[]
    if blur:
        ids=sorted(set(round((len(pts)-1)*i/4) for i in range(5)))
        select='+'.join(f'eq(n\\,{i})' for i in ids)
        raw=run(['ffmpeg','-nostdin','-filter_threads','1',*common,'-i',str(path),'-map','0:v:0','-vf',
                 'select='+select+',scale=160:120:flags=area,format=gray','-fps_mode','passthrough',
                 '-frames:v',str(len(ids)),'-f','rawvideo','pipe:1'])
        size=160*120
        if len(raw)!=len(ids)*size: raise ValueError('Incomplete blur samples.')
        scores=[(i,laplacian(raw[n*size:(n+1)*size])) for n,i in enumerate(ids)]
    return pts,scores

def unavailable(cfg,reason):
    return dict(events=[],checks={k:dict(status='unavailable',reason=reason)
                                   for k in ('video','blur') if cfg[k]})

def assess(pts,scores,cfg):
    result=dict(events=[],checks={})
    def event(rule,i,kind,evidence,threshold,limitation):
        t=pts[i]-pts[0] if pts[i] is not None and pts[0] is not None else None
        result['events'].append(dict(rule=rule,video_frame=i,time=t,kind=kind,evidence=evidence,
                                    threshold=threshold,limitation=limitation))
    if cfg['video']:
        threshold=cfg['video_gap']/cfg['fps']
        valid=anomalies=0
        for i,(a,b) in enumerate(zip(pts,pts[1:]),1):
            if a is None or b is None: continue
            valid+=1
            if b<=a or b-a>threshold+1e-9:
                anomalies+=1
                if anomalies>50: continue
                event('video',i,'Video timestamp',f'PTS {a:.6f} → {b:.6f} s, Δ {(b-a)*1000:.4f} ms',
                      f'0 < Δ ≤ {threshold*1000:.5g} ms',
                      'Variable rate, clock issues or editing can explain this. No confirmed frame loss.')
        check=dict(status='flagged' if result['events'] else 'clear',intervals=valid,anomalies=anomalies,omitted=max(anomalies-50,0))
        if not valid or valid!=len(pts)-1:
            check.update(status='unavailable',reason='Incomplete presentation timestamps or fewer than two frames.')
        result['checks']['video']=check
    if cfg['blur']:
        for i,value in scores:
            if value<cfg['sharpness']:
                event('blur',i,'Possible blur',f'Laplacian variance {value:.4g}',
                      f"Variance < {cfg['sharpness']:g}",
                      'Low texture, lighting, compression or motion may also lower this sampled score.')
        result['checks']['blur']=dict(status='flagged' if any(v<cfg['sharpness'] for _,v in scores) else 'clear',
                                      samples=[dict(frame=i,variance=v) for i,v in scores])
        if not scores:
            result['checks']['blur']=dict(status='unavailable',reason='No decoded samples.')
    return result

class MeasurementCache:
    """Local to one server. Keep raw measurements, never verdicts or frames."""
    def __init__(self,max_files=2048,max_frames=500000):
        self.max_files=max_files
        self.max_frames=max_frames
        self.frames=0
        self.lock=threading.Lock()
        self.entries=OrderedDict()

    def read(self,path,stat,blur):
        key=(path,stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)
        with self.lock:
            cached=self.entries.get(key)
            if cached is not None and (not blur or cached[1]):
                self.entries.move_to_end(key)
                times,scores=cached
                return [None if math.isnan(t) else t for t in times],scores
        # Never hold the cache lock during decoder I/O.
        result=decode(path,blur)
        pts,scores=result
        times=array('d',(math.nan if t is None else t for t in pts))
        with self.lock:
            old=self.entries.pop(key,None)
            if old:
                self.frames-=len(old[0])
            self.entries[key]=(times,scores)
            self.frames+=len(times)
            while len(self.entries)>self.max_files or self.frames>self.max_frames:
                _,(evicted,_)=self.entries.popitem(last=False)
                self.frames-=len(evicted)
        return result

def inspect(path,cfg,cache=None):
    if not (cfg['video'] or cfg['blur']): return dict(events=[],checks={})
    try:
        path=path.resolve()
        stat=path.stat()
        if not 0<stat.st_size<=MAX_VIDEO: raise ValueError('Empty or over 2 GiB.')
        with SLOTS:
            measurements=cache.read(path,stat,cfg['blur']) if cache else decode(path,cfg['blur'])
            return assess(*measurements,cfg)
    except FileNotFoundError:
        return unavailable(cfg,'Missing footage or FFmpeg tools.')
    except subprocess.TimeoutExpired:
        return unavailable(cfg,'Decoder timed out.')
    except (ValueError,OSError) as exc:
        return unavailable(cfg,str(exc))

def enrich(ep,cfg,findings,views):
    ts=ep['data']['timestamp']
    coverage=[]
    unavailable_rules=[]
    def unknown(rule,reason,camera=None):
        unavailable_rules.append(dict(rule=rule,reason=reason,camera=camera))
    if cfg['timing'] and (len(ts)<2 or not all(isinstance(t,float) for t in ts)):
        unknown('timing','Incomplete CSV timing evidence. At least two finite timestamps required.')
    duration=None
    if all(isinstance(t,float) for t in ts) and all(b>a for a,b in zip(ts,ts[1:])):
        duration=ts[-1]-ts[0]+1/cfg['fps']
    if cfg['duration']:
        if duration is None:
            unknown('duration','Missing or non-increasing CSV timestamps.')
        elif duration<cfg['minimum']-1e-6 or duration>cfg['maximum']+1e-6:
            findings.append(dict(frame=len(ts)-1,kind='Duration',signal='episode',evidence=f'{duration:.8g} s',
                                threshold=f"{cfg['minimum']:g}–{cfg['maximum']:g} s inclusive",
                                limitation='CSV span plus one expected frame period. Pauses and clock offsets affect it.'))
    for f in findings:
        f['time']=ts[f['frame']] if isinstance(ts[f['frame']],float) else None
    for view in views:
        name=view['name']
        checks=view['checks']
        coverage.append(dict(name=name,checks=checks))
        for rule in ('video','blur'):
            if cfg[rule] and checks.get(rule,{}).get('status') in (None,'unavailable'):
                unknown(rule,checks.get(rule,{}).get('reason','No measurement.'),name)
        for f in view['events']:
            if cfg[f['rule']]:
                i=round(f['time']*(ep.get('recorded_fps') or cfg['fps'])) if f['time'] is not None else f['video_frame']
                findings.append(dict(**f,signal=name,camera=name,frame=max(0,min(i,len(ts)-1))))
    if not views:
        for rule in ('video','blur'):
            if cfg[rule]: unknown(rule,'No associated camera.')
    return dict(duration_s=duration,coverage=coverage,unavailable=unavailable_rules,
                status='flagged' if findings else 'unavailable' if unavailable_rules else
                       'clear' if any(cfg[k] for k in TOGGLES) else 'disabled')
