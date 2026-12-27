"""Local, dependency-free robot episode reviewer."""
import argparse
from privacy import redact
import s3_import
import uuid
import threading
from concurrent.futures import ThreadPoolExecutor
import tempfile
import batch
from batch import DEFAULT, settings
import csv
import hashlib
import io
import json
import math
import mimetypes
import re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
SOURCE = 'https://huggingface.co/datasets/lerobot/svla_so101_pickplace'
LIMITS = {
    'Missing value': 'An empty field may reflect an optional signal.',
    'Non-finite value': 'Check serialization and sensor validity upstream.',
    'Duplicate time': 'Clock rounding may merge distinct samples.',
    'Reversed time': 'The clock may have reset or rows may be reordered.',
    'Timing jitter': 'Variable-rate collection may be intentional.',
    'Time gap': 'A pause can look like dropped samples.',
    'Signal jump': 'Fast motion or angle wrap can also explain this change.'
}
WARNING = 'Review cues only. No physical fault or task success is inferred.'
def parse(raw, title, origin='Local CSV'):
    reader = csv.reader(io.StringIO(raw.lstrip('\ufeff')), strict=True)
    keys = [k.strip() for k in next(reader, [])]
    if len(set(keys)) != len(keys) or 'timestamp' not in keys:
        raise ValueError('Use unique headers including timestamp.')
    for k in keys:
        if k!='timestamp' and not re.fullmatch(r'(action|state|pred)\.[\w.-]+', k):
            raise ValueError(f'Unexpected column {k}. Use action.name, state.name or pred.name.')
        if k.startswith('pred.') and 'action.'+k[5:] not in keys:
            raise ValueError(f'No matching action for {k}')
    if len(keys)<2 or len(keys)>128:
        raise ValueError('Include 1–127 signal columns.')
    data = {k:[] for k in keys}
    for i,row in enumerate(reader,2):
        if len(row)>len(keys) or i>10001:
            raise ValueError(f'Extra fields or over 10,000 rows at line {i}.')
        for k,s in zip(keys,row+['']*(len(keys)-len(row))):
            try:
                val = float(s) if s.strip() else None
            except ValueError:
                raise ValueError(f'Expected a number at line {i}, {k}')
            if val is not None and not math.isfinite(val):
                val = str(val)
            elif val is not None and abs(val)>1e100:
                raise ValueError('Magnitude exceeds supported range.')
            data[k].append(val)
    if not data['timestamp']:
        raise ValueError('No samples.')
    return dict(title=title, origin=origin, data=data, frames=len(data['timestamp']),
                id=hashlib.sha256(raw.encode()).hexdigest(), cameras=[])

def metrics(errors, total):
    n=len(errors)
    return dict(pairs=n, excluded=total-n,
                mae=math.fsum(map(abs,errors))/n if n else None,
                rmse=math.sqrt(math.fsum(x*x for x in errors)/n) if n else None)

def analyze(ep, rules, views=None):
    cfg=settings(rules)
    period=1000/cfg['fps']
    findings=[]
    def flag(kind,key,evidence,threshold):
        findings.append(dict(frame=i,kind=kind,signal=key,evidence=evidence,
                             threshold=threshold, limitation=LIMITS[kind]))
    data=ep['data']
    for i in range(ep['frames']):
        for key,col in data.items():
            value=col[i]
            if not isinstance(value,float):
                if cfg['missing' if value is None else 'nonfinite']:
                    flag('Missing value' if value is None else 'Non-finite value',key,
                         value or 'empty','Required finite number')
                continue
            if not i or not isinstance(col[i-1],float):
                continue
            prev=col[i-1]
            delta=value-prev
            if key=='timestamp':
                if not cfg['timing']: continue
                ms=delta*1000
                evidence=f'{ms:.6g} ms interval'
                if abs(ms)<=cfg['epsilon']:
                    flag('Duplicate time',key,evidence,f"|Δt| ≤ {cfg['epsilon']:g} ms")
                elif ms<0:
                    flag('Reversed time',key,evidence,'Δt < 0')
                elif ms>period*cfg['gap']+1e-9:
                    flag('Time gap',key,evidence,f"Δt > {period*cfg['gap']:.6g} ms")
                elif abs(ms-period)>period*cfg['jitter']/100+1e-9:
                    flag('Timing jitter',key,evidence,f"{period:.6g} ms ± {cfg['jitter']:g}%")
            elif cfg['jumps'] and not key.startswith('pred.') and abs(delta)>cfg['step']:
                flag('Signal jump',key,f'{prev:.5g} → {value:.5g} (Δ {delta:+.5g})',
                     f"|Δ| > {cfg['step']:g} units/frame")
    scores={}
    errors=[]
    for key,col in data.items():
        if key.startswith('pred.'):
            diffs=[p-a for p,a in zip(col,data['action.'+key[5:]])
                   if isinstance(p,float) and isinstance(a,float)]
            errors.extend(diffs)
            scores[key[5:]]=metrics(diffs,len(col))
    if views is None:
        views=[dict(name=name,**batch.inspect(ROOT/url.lstrip('/'),cfg))
               for name,url in zip(ep.get('names',[]),ep['cameras'])]
    details=batch.enrich(ep,cfg,findings,views)
    return dict(**ep, **details, rules=cfg, findings=findings, warning=WARNING, evaluation=scores,
                pooled=metrics(errors,len(scores)*ep['frames']) if scores else None)

def asset(name):
    path=ROOT/name
    return path.is_file() and not path.is_symlink() and path.resolve()==path


def public_sample():
    for i in range(4):
        if not asset(f'sample/{i}.csv'):
            continue
        ep=parse((ROOT/f'sample/{i}.csv').read_text(),f'Episode {i:03}','LeRobot')
        videos=[(label,f'/sample/{i}-{key}.mp4') for key,label in
                [('up','Top camera'),('side','Side camera')] if asset(f'sample/{i}-{key}.mp4')]
        ep.update(source=SOURCE, license='Apache-2.0', task='Pick and place',
                  robot='so100_follower', names=[v[0] for v in videos], task_index=0, recorded_fps=30,
                  thumb=f'/sample/{i}.jpg' if asset(f'sample/{i}.jpg') else None,
                  cameras=[v[1] for v in videos])
        yield ep


def load_csv(path):
    for i in range(4):
        if path.resolve() == ROOT/f'sample/{i}.csv' and asset(f'sample/{i}.csv'):
            return next(e for e in public_sample() if e['title']==f'Episode {i:03}')
    return parse(path.read_text(encoding='utf8'),path.name)


def demonstration():
    info=dict(video=asset('sample/0-side.mp4'),poster=asset('static/robot-poster.jpg'))
    if asset('sample/0.csv'):
        try:
            lift=parse((ROOT/'sample/0.csv').read_text(),'demo')['data']['action.shoulder_lift']
            if len(lift)==303 and all(isinstance(x,float) for x in lift):
                info['lift']=lift
        except (OSError,ValueError,KeyError,csv.Error):
            pass
    return info


def library():
    yield from public_sample()
    for j,label in enumerate(['Timing errors','Signal spikes','Missing values','Clean reference']):
        lines=['timestamp,action.arm,state.arm,pred.arm']
        for i in range(180):
            t=i/30
            a=20*math.sin(t*2)
            if j==0:
                t+=.3*(i>=90)
                if i==32: t=31/30
                if i==60: t-=.05
                if i==130: t+=.012
            lines.append(f"{t},{'NaN' if i==65 and j==2 else a+40*(j==1 and i==80)},{'' if i==120 and j==2 else 20*math.sin(2*t-.2)},{20*math.sin(i/15-.1)}")
        yield parse('\n'.join(lines),label,'Synthetic')

def report(ep, fmt):
    obj={k:v for k,v in ep.items() if k!='data'}
    if 'location' in ep:
        obj['cameras']=ep['names']
        for field in ('location','associations','csv_path'):
            obj.pop(field,None)
    # Only validated numeric metric objects can bypass field-name masking.
    evaluation=obj.pop('evaluation', {})
    ep=redact(obj)
    ep['evaluation']={redact(name):metrics for name,metrics in evaluation.items()}
    if fmt=='json':
        return json.dumps(ep,indent=2,allow_nan=False)
    lines=[ep['title']+' • '+ep['origin'],ep['warning'],f"{ep['frames']} frames, {len(ep['findings'])} findings",
           ep.get('location',ep.get('source',''))+' '+ep.get('license',''),str(ep['rules']), '']
    lines.append('Status: '+ep['status'])
    for u in ep['unavailable']:
        lines.append(f"Unavailable • {u['camera'] or 'episode'} • {u['rule']} • {u['reason']}")
    for c in ep['coverage']:
        lines.append(c['name']+' • '+str(c['checks']))
    for f in ep['findings']:
        prefix=f"Camera frame {f['video_frame']} • " if 'video_frame' in f else ''
        lines.append(prefix+(f"{f['time']:.6g} s • " if f['time'] is not None else '')+'CSV frame {frame} • {kind} • {signal} • {evidence} • {threshold} • {limitation}'.format(**f))
    if ep['pooled']:
        lines+=['','Predicted vs logged actions, aligned by row in native units']
        for k,m in [('Overall',ep['pooled']),*ep['evaluation'].items()]:
            lines.append(f"{k}  MAE {m['mae']}  RMSE {m['rmse']}  pairs {m['pairs']}  excluded {m['excluded']}")
    if ep.get('annotation'):
        lines+=['','Review: '+str(ep['annotation'])]
    return '\n'.join(lines)

def read_entry(root,entry,index,collection_id=''):
    if entry['errors']: raise ValueError('; '.join(entry['errors']))
    if isinstance(root, s3_import.Collection):
        ep=parse(root.text(entry['csv']),entry['title'],root.origin)
        ep['location']=root.uri
        ep['associations']=entry['views']
        ep['csv_path']=entry['csv']
        ep['id']=hashlib.sha256((root.origin+root.uri+entry['csv']+ep['id']).encode()).hexdigest()
        route=f'/recording/{collection_id}'
    else:
        path=root/entry['csv']
        if path.stat().st_size>12000000: raise ValueError('CSV exceeds 12 MB.')
        ep=parse(path.read_text(encoding='utf8'),entry['title'],'Batch')
        identity=[str(root.resolve()),entry['csv'],ep['id']]
        for view in entry['views']:
            stat=(root/view['path']).stat()
            identity.append([view['name'],view['path'],stat.st_size,stat.st_mtime_ns,stat.st_ino])
        ep['id']=hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        route='/media'
    ep['names']=[v['name'] for v in entry['views']]
    ep['cameras']=[f'{route}/{index}/{i}' for i in range(len(entry['views']))]
    return ep

def probe_entry(root,entry,cfg,cache=None):
    if isinstance(root, s3_import.Collection):
        return [root.measure(v,cfg) for v in entry['views']]
    return [dict(name=v['name'],**batch.inspect(root/v['path'],cfg,cache)) for v in entry['views']]

def batch_reports(root,rules,fmt):
    # The CLI has no browser workers. Parallelize only cameras from the
    # current episode, keeping report order stable and memory bounded.
    with ThreadPoolExecutor(max_workers=3) as pool:
        remote=isinstance(root,s3_import.Collection)
        for i,e in enumerate(root.entries if remote else batch.folder(root)):
            try:
                ep=read_entry(root,e,i)
                if rules['video'] or rules['blur']:
                    def measure(view):
                        if remote: return root.measure(view,rules)
                        return dict(name=view['name'],**batch.inspect(root/view['path'],rules))
                    views=list(pool.map(measure,e['views']))
                else:
                    views=probe_entry(root,e,rules)
                result=analyze(ep,rules,views)
                result['cameras']=e['views']
                yield report(result,fmt)
            except (OSError,ValueError,csv.Error) as exc:
                error=redact(dict(title=e['title'],status='invalid',error=str(exc)))
                yield json.dumps(error) if fmt=='json' else error['title']+' • Invalid: '+error['error']

PUBLIC_FILES={'/static/'+x for x in ('home.html','home.css','home.js','arm.svg','robot-poster.jpg',
                                    'index.html','style.css','app.js')}
PUBLIC_FILES.update({'/sample/NOTICE.md','/sample/LICENSE'})
PUBLIC_FILES.update(f'/sample/{i}{suffix}' for i in range(4)
                    for suffix in ('.jpg','.csv','-up.mp4','-side.mp4'))


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code='-', size='-'):
        # Avoid logging query strings, media references or paths.
        self.log_message('%s %s',self.command,code)

    def send(self, body, mime='application/json', code=200, extra=None):
        if not isinstance(body,bytes):
            body=json.dumps(body,allow_nan=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Content-Security-Policy',"default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        for k,v in (extra or {}).items():
            self.send_header(k,v)
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):
            pass  # Browser cancelled a media request after seeking.

    def valid_host(self):
        if self.headers.get('Host') not in {f'{h}:{self.server.server_port}' for h in ('localhost','127.0.0.1')}:
            self.send_error(403)
            return False
        return True

    def media(self,file):
        try:
            size=file.stat().st_size
            stream=file.open('rb')
        except OSError:
            return self.send_error(404)
        with stream:
            match=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
            start,end=0,size-1
            if match:
                start=int(match[1])
                end=min(end,int(match[2] or end))
            if start>end: return self.send_error(416)
            self.send_response(206 if match else 200)
            if match: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            self.send_header('Accept-Ranges','bytes')
            self.send_header('Content-Type',mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            remaining=end-start+1
            self.send_header('Content-Length',str(remaining))
            self.end_headers()
            stream.seek(start)
            try:
                while remaining:
                    block=stream.read(min(262144,remaining))
                    if not block: break
                    self.wfile.write(block)
                    remaining-=len(block)
            except (BrokenPipeError,ConnectionResetError):
                pass

    def preview(self,p):
        if not self.server.s3_mode:
            raise ValueError('S3 is disabled. Start the server with --enable-s3 or --s3-fixture DIR.')
        bucket,prefix=s3_import.location(p['bucket'],p['prefix'])
        if set(p)!={'bucket','prefix'}:
            raise ValueError('Only a bucket and prefix are accepted.')
        fixture=self.server.s3_mode=='fixture'
        if len(self.server.collections)>=16:
            raise ValueError('Preview limit reached. Restart the server for another session.')
        client=self.server.fixture if fixture else s3_import.aws_client()
        source=s3_import.Collection(client,bucket,prefix,fixture)
        token=uuid.uuid4().hex
        with self.server.catalog_lock:
            if len(self.server.collections)>=16:
                raise ValueError('Preview limit reached. Restart the server for another session.')
            self.server.collections[token]=source
        return self.send(dict(collection=token,entries=source.entries,location=source.uri,origin=source.origin))

    def recording(self,match):
        sent=False
        try:
            source=self.server.collections[match[1]]
            entry=source.entries[int(match[2])]
            if entry['errors']: return self.send_error(404)
            name=entry['views'][int(match[3])]['path']
            size=source.objects[name][0]
            if not size: return self.send_error(416)
            span=None
            start,end=0,size-1
            value=self.headers.get('Range')
            if value:
                bounds=re.fullmatch(r'bytes=(\d*)-(\d*)',value)
                if not bounds or not any(bounds.groups()): return self.send_error(416)
                if bounds[1]:
                    start=int(bounds[1])
                    end=min(end,int(bounds[2] or end))
                else:
                    start=max(0,size-int(bounds[2]))
                if start>end: return self.send_error(416)
                span=start,end
            with source.stream(name,span) as blocks:
                self.send_response(206 if span else 200)
                if span: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                self.send_header('Content-Type',mimetypes.guess_type(name)[0] or 'application/octet-stream')
                self.send_header('Content-Length',str(end-start+1))
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Accept-Ranges','bytes')
                self.send_header('Cache-Control','no-store')
                self.end_headers()
                sent=True
                for block in blocks: self.wfile.write(block)
        except (KeyError,IndexError):
            return self.send_error(404)
        except (ValueError,OSError):
            if not sent: return self.send_error(502,'Recording unavailable')
            self.close_connection=True

    def do_GET(self):
        if not self.valid_host(): return
        path=self.path.split('?')[0]
        if path=='/catalog':
            return self.send(dict(entries=self.server.entries,rules=self.server.rules,s3=self.server.s3_mode))
        recording=re.fullmatch(r'/recording/([0-9a-f]{32})/(\d+)/(\d+)',path)
        if recording: return self.recording(recording)
        media=re.fullmatch(r'/media/(\d+)/(\d+)',path)
        if media:
            try:
                entry=self.server.entries[int(media[1])]
                if entry['errors']: return self.send_error(404)
                v=entry['views'][int(media[2])]
                return self.media(self.server.root/v['path'])
            except (IndexError,ValueError): return self.send_error(404)
        if path=='/library':
            return self.send([analyze(e,self.server.rules) for e in self.server.episodes])
        if path=='/demo': return self.send(demonstration())
        if path=='/example.csv':
            return self.send(b'timestamp,action.arm,state.arm,pred.arm\n0,1,1,1.5\n0.033333,2,1.9,2\n0.066667,3,2.9,2\n','text/csv')
        path={'/':'/static/home.html','/workspace':'/static/index.html','/workspace/':'/static/index.html'}.get(path,path)
        if path not in PUBLIC_FILES or not asset(path[1:]):
            return self.send_error(404)
        if path.endswith('.mp4'): return self.media(ROOT/path[1:])
        body=(ROOT/path[1:]).read_bytes()
        mime=mimetypes.guess_type(path)[0] or 'text/plain'
        if path in ('/sample/NOTICE.md','/sample/LICENSE'): mime='text/plain; charset=utf-8'
        extra={'Accept-Ranges':'bytes'}
        match=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
        if match:
            start=int(match[1])
            end=min(int(match[2] or len(body)),len(body)-1)
            if start>end: return self.send_error(416)
            extra['Content-Range']=f'bytes {start}-{end}/{len(body)}'
            return self.send(body[start:end+1],mime,206,extra)
        self.send(body,mime,200,extra)

    def do_POST(self):
        if not self.valid_host(): return
        if self.headers.get('Origin') not in (None,'http://'+self.headers['Host']):
            return self.send_error(403)
        if self.path=='/probe' and self.headers.get('X-Episode-Rules'):
            try:
                cfg=settings(json.loads(self.headers['X-Episode-Rules']))
                self.connection.settimeout(60)
                remaining=int(self.headers.get('Content-Length',0))
                if not 0<remaining<=batch.MAX_VIDEO: raise ValueError('Empty or over 2 GiB.')
                with self.server.transfers, tempfile.NamedTemporaryFile() as tmp:
                    while remaining:
                        chunk=self.rfile.read(min(262144,remaining))
                        if not chunk: raise ValueError('Incomplete recording.')
                        tmp.write(chunk)
                        remaining-=len(chunk)
                    tmp.flush()
                    return self.send(batch.inspect(Path(tmp.name),cfg))
            except (OSError,ValueError,TypeError,AttributeError) as exc:
                return self.send(dict(error=str(exc)),code=400)
        if self.headers.get('Content-Type')!='application/json' or self.path not in ('/check','/export','/index','/rules','/s3/preview','/summary'):
            return self.send_error(400)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=16000000: raise ValueError('Request limit 16 MB.')
            p=json.loads(self.rfile.read(n))
            if self.path=='/summary': return self.send(redact(p))
            if self.path=='/s3/preview': return self.preview(p)
            if self.path=='/index': return self.send(batch.index_files(p['paths'],p.get('manifest')))
            cfg=settings(p['rules'])
            if self.path=='/rules': return self.send(cfg)
            views=p.get('views')
            if 'batch' in p:
                idx=int(p['batch'])
                if idx<0: raise ValueError('Invalid episode index.')
                token=p.get('collection')
                if token is not None:
                    root=self.server.collections.get(token)
                    if not root: raise ValueError('Preview expired. Import the prefix again.')
                    entry=root.entries[idx]
                else:
                    root=self.server.root
                    entry=self.server.entries[idx]
                ep=read_entry(root,entry,idx,token)
                if views is None: views=probe_entry(root,entry,cfg,self.server.measurements)
            elif 'csv' in p:
                ep=parse(p['csv'],p['title'],p.get('origin','Local CSV'))
                ep['names']=[v['name'] for v in views or []]
            else:
                ep=self.server.episodes[int(p['index'])]
            result=analyze(ep,cfg,views)
            if p.get('summary') and views is not None:
                result['keys']=list(result.pop('data'))
                result['count']=len(result['findings'])
                result['kinds']=list(dict.fromkeys(f['kind'] for f in result.pop('findings')))
                # Preserve only camera events so opening the plot doesn't decode again.
                result['views']=views
                return self.send(result)
            if self.path=='/export':
                result['annotation']=p.get('annotation')
                return self.send(dict(text=report(result,p['format'])))
            self.send(result)
        except (ValueError,KeyError,IndexError,TypeError,csv.Error,AttributeError,OverflowError,OSError) as exc:
            self.send(dict(error=str(exc)),code=400)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=['serve','check'])
    cli.add_argument('files',nargs='*',type=Path)
    cli.add_argument('--batch',type=Path,help='Directory with episode folders or manifest.csv')
    cli.add_argument('--s3',nargs=2,metavar=('BUCKET','PREFIX'),help='check a read-only S3 prefix')
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--enable-s3',action='store_true',help='allow S3 previews in the local portal')
    mode.add_argument('--s3-fixture',type=Path,help='simulate fixture/episodes/ from a local directory')
    cli.add_argument('--port',type=int,default=8765)
    cli.add_argument('--format',choices=['json','text'],default='text')
    for k,v in DEFAULT.items():
        if k in batch.TOGGLES and not v:
            cli.add_argument('--'+k,action='store_const',const=1,default=0)
        elif k in batch.TOGGLES:
            cli.add_argument('--skip-'+k,dest=k,action='store_const',const=0,default=1)
        else:
            cli.add_argument('--'+k,type=float,default=v)
    args=cli.parse_args()
    rules={k:getattr(args,k) for k in DEFAULT}
    try:
        rules=settings(rules)
        if sum(bool(x) for x in (args.batch,args.files,args.s3))>1:
            cli.error('Choose --batch, --s3 or positional CSV files.')
        if args.s3 and args.command!='check': cli.error('Use serve --enable-s3 and select a prefix in Import.')
        if args.enable_s3 and args.command!='serve': cli.error('--enable-s3 is a server option.')
        if args.s3_fixture and args.command=='check' and not args.s3:
            cli.error('Supply --s3 fixture episodes with --s3-fixture.')
        fixture=s3_import.FixtureClient(args.s3_fixture) if args.s3_fixture else None
        if (args.batch or args.s3) and args.command=='check':
            source=args.batch
            if args.s3:
                bucket,prefix=s3_import.location(*args.s3)
                source=s3_import.Collection(fixture or s3_import.aws_client(),bucket,prefix,bool(fixture))
            first=True
            for item in batch_reports(source,rules,args.format):
                print(('[' if first else ',') if args.format=='json' else '',item)
                first=False
            if args.format=='json': print(']')
            return
        local=[load_csv(f) for f in args.files]
        if args.command=='check':
            items=[report(analyze(e,rules),args.format) for e in local or library()]
            print('[\n'+',\n'.join(items)+'\n]' if args.format=='json' else '\n\n'.join(items))
            return
        episodes=local+[e for e in library() if not any(x['id']==e['id'] for x in local)]
        entries=batch.folder(args.batch) if args.batch else []
        server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
        server.s3_mode='fixture' if fixture else 'aws' if args.enable_s3 else None
        server.fixture=fixture
        server.transfers=threading.BoundedSemaphore(2)
        server.collections={}
        server.catalog_lock=threading.Lock()
        server.measurements=batch.MeasurementCache()
        server.entries,server.root=entries,args.batch
        server.episodes,server.rules=episodes,rules
        print(f'http://127.0.0.1:{server.server_port}'+('/workspace' if args.batch or args.files else ''),flush=True)
        server.serve_forever()
    except (OSError,ValueError,csv.Error) as exc:
        cli.error(str(exc))
    except KeyboardInterrupt:
        pass
if __name__=='__main__':
    main()
