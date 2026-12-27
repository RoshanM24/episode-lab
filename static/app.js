'use strict'
const $=id=>document.getElementById(id)
const paths={
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
 download:'M12 3v13m-5-5 5 5 5-5M4 15v5h16v-5',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
 sort:'M3 5h12M3 11h9M3 17h6M18 7v14m-4-4 4 4 4-4',
 compare:'M9 4H3v16h6zM21 4h-6v16h6z',
 settings:'M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 wave:'M2 12h5l3-9 4 18 3-9h5',note:'M4 4h10M4 4v16h16v-9M9 15l1-4 9-9 3 3-9 9z',
 play:'M7 4v16l13-8z',pause:'M7 5h3v14H7zM15 5h3v14h-3z',
 back:'M5 5v14M19 5v14L7 12z',next:'M19 5v14M5 5v14l12-7z',
 camera:'M3 6h12v12H3zM15 10l6-4v12l-6-4',
 alert:'M12 3 2 21h20zM12 10v4m0 3v.2'}
function icon(k){return `<svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" fill="${['play','pause'].includes(k)?'currentColor':'none'}"><path d="${paths[k]}"/></svg>`}
document.querySelectorAll('[data-i]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.i)))
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const colors=['#6848e9','#0aaa99','#e48927']
const finite=Number.isFinite
const fmt=n=>finite(n)?Number(n.toPrecision(5)).toString():'—'
const table=rows=>'<table>'+rows.map(r=>'<tr>'+r.map(s=>'<td>'+esc(s)+'</td>').join('')+'</tr>').join('')+'</table>'
let items=[],current,rules,frame=0,tab='findings',sorted=false,playing=false,clock,base,raf,timeout
function error(msg){
 ($('modal').open?$('modal'):document.body).append($('error'))
 $('error').textContent=msg
 $('error').hidden=false
 clearTimeout(timeout)
 timeout=setTimeout(()=>$('error').hidden=true,6000)
}
window.onunhandledrejection=e=>error(e.reason.message)
async function post(payload,path='/check'){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
 const x=await r.json()
 if(!r.ok)throw Error(x.error)
 return x
}
function note(e){
 try{return JSON.parse(localStorage.getItem('review-'+e.id))||{}}catch{return {}}
}
function save(status){
 try{
 localStorage.setItem('review-'+current.id,JSON.stringify({status,notes:$('notes').value}))
 $('saved').textContent='Saved locally'
 updateStatus()
 list()
 }catch{error('Local storage unavailable. Notes could not be saved.')}
}
function updateStatus(){
 for(const b of $('status').children)b.classList.toggle('active',note(current).status===b.textContent)
}
$('notes').oninput=()=>save(note(current).status)
for(const b of $('status').children)b.onclick=()=>save(b.classList.contains('active')?'':b.textContent)
let resultPage=0, page=0, requestId=0, running=false, cancelled=false, session=[], selectedUrls=[]
const count=e=>e.count??e.findings?.length??0
const kinds=e=>e.kinds||[...new Set((e.findings||[]).map(f=>f.kind))]
const ready=e=>!['invalid','pending','running','stopped'].includes(e.status)
const status=e=>e.status==='clear'?'Clear':e.status[0].toUpperCase()+e.status.slice(1)
const tone=e=>({clear:'ok',invalid:'bad',unavailable:'warn',flagged:'warn'}[e.status]||'')
function matches(e,q,f){
 if(!q&&f==='All episodes')return true
 const text=[e.title,e.origin,e.location,e.task,e.robot,e.error,...(e.names||[]),...kinds(e),...(e.keys||Object.keys(e.data||{})),e.id&&note(e).notes]
 return text.join(' ').toLowerCase().includes(q.toLowerCase())&&
 ['All episodes',e.origin,e.location?'S3':'',status(e),e.unavailable?.length?'Unavailable':'',count(e)?'With findings':e.status==='clear'?'No findings':'',...kinds(e),e.id&&note(e).status].includes(f)
}
let previousList=''
function list(background=false){
 const entries=items.filter(e=>matches(e,$('search').value,$('filter').value))
 if(sorted)entries.sort((a,b)=>count(b)-count(a))
 $('count').textContent=entries.length
 const pages=Math.ceil(entries.length/40)
 page=Math.min(page,Math.max(0,pages-1))
 const visible=entries.slice(page*40,page*40+40)
 const stamp=JSON.stringify([page,entries.length,visible.map(e=>[e.title,e.status,count(e),e.id])])
 if(background===true&&previousList===stamp)return
 previousList=stamp
 $('episodes').innerHTML=entries.length?'':'<p>No matching episodes</p>'
 let group
 for(const e of visible){
 if(!sorted&&e.origin!==group){
 group=e.origin
 $('episodes').insertAdjacentHTML('beforeend','<div class="group">'+({LeRobot:'SO101 · Pick & place',Synthetic:'Synthetic demo','Local CSV':'Local imports',Batch:'Batch import',S3:'Amazon S3','S3 fixture':'S3 · Offline fixture'}[group])+'</div>')
 }
 const b=document.createElement('button'),n=count(e)
 b.className='item'+(e===current?' active':'')
 b.title=e.title+' · '+(e.error||status(e))
 const sub=ready(e)?[(e.id&&note(e).status)||e.frames+' frames',finite(e.duration_s)?Number(e.duration_s.toFixed(2))+'s':'—'].join(' · '):status(e)
 b.innerHTML=(e.thumb?`<img src="${e.thumb}" alt="">`:'<span class="thumb">'+icon(e.names?.length?'camera':'wave')+'</span>')+
 `<div><strong>${esc(e.title)}</strong><small>${esc(sub)}</small></div><span class="push qty ${tone(e)}">${n||(e.status==='clear'?'✓':e.status==='invalid'||e.status==='unavailable'?'!':'–')}</span>`
 b.onclick=()=>openEpisode(e)
 $('episodes').append(b)
 }
 $('pages').innerHTML=''
 if(pages>1){
 $('pages').innerHTML=`<button id="prevPage" aria-label="Previous page">‹</button><small>${page+1} / ${pages}</small><button id="nextPage" aria-label="Next page">›</button>`
 $('prevPage').disabled=!page;$('nextPage').disabled=page===pages-1
 $('prevPage').onclick=()=>{page--;list();document.querySelector('aside').scrollTop=0}
 $('nextPage').onclick=()=>{page++;list();document.querySelector('aside').scrollTop=0}
 }
}
$('filter').onchange=$('search').oninput=()=>{page=0;list()}
$('sort').onclick=()=>{$('sort').classList.toggle('active',sorted=!sorted);page=0;list()}
const durationLabel=e=>finite(e.duration_s)?e.duration_s.toFixed(2):'—'
const fps=e=>e.recorded_fps||e.rules.fps
const channels=e=>[...new Set(Object.keys(e.data).filter(k=>k!=='timestamp').map(k=>k.slice(k.indexOf('.')+1)))]
async function payload(e){
 const p={...e.payload}
 if(e.file){
 if(e.file.size>12000000)throw Error('CSV exceeds 12 MB.')
 p.csv=new TextDecoder('utf-8',{fatal:true}).decode(await e.file.arrayBuffer())
 p.title=e.title;p.origin=e.origin
 }
 return p
}
async function detail(e){
 if(e.data)return e
 return post({...await payload(e),rules:e.rules,views:e.views})
}
async function openEpisode(e,start=0){
 if(!ready(e))return error(e.error||'Waiting for the batch scan.')
 const id=++requestId
 const data=await detail(e)
 if(id!==requestId||!ready(e))return
 if(current!==e&&current?.lazy){delete current.data;delete current.findings}
 if(session.includes(e)&&!session.includes(current))page=0
 Object.assign(e,data)
 if(e.lazy)e.id=e.reviewKey
 select(e,start)
}
function select(e,start=0){
 $('workspace').hidden=false
 stop()
 videos().forEach(v=>{v.removeAttribute('src');v.load()})
 selectedUrls.forEach(url=>URL.revokeObjectURL(url))
 selectedUrls=e.videos?.map(v=>URL.createObjectURL(v.file))||[]
 if(e.videos)e.cameras=selectedUrls
 current=e
 $('title').textContent=e.title
 $('cameras').classList.toggle('multi',e.cameras.length>2)
 $('origin').textContent=e.origin
 $('meta').textContent=[e.task||(e.origin==='Synthetic'?'Generated signals':'Recorded signals'),e.frames+' frames',fps(e)+' FPS',durationLabel(e)+' s logged'].join('   ·   ')
 $('notes').value=note(e).notes||''
 $('saved').textContent='Local only'
 updateStatus()
 list()
 $('channel').innerHTML=channels(e).map(c=>`<option value="${esc(c)}">${esc(c.replaceAll('_',' '))}</option>`).join('')
 const first=e.findings.find(f=>e.data[f.signal]&&f.signal!=='timestamp')
 if(first)$('channel').value=first.signal.split('.').slice(1).join('.')
 $('seek').max=e.frames-1
 $('markers').innerHTML=[...new Set(e.findings.map(f=>f.frame))].map(i=>`<i style="left:${100*i/Math.max(1,e.frames-1)}%"></i>`).join('')
 $('cameras').innerHTML=e.cameras.map((src,i)=>`<div class="view"><video muted playsinline preload="metadata" src="${esc(src)}"></video><span class="tag">${icon('camera')} ${esc(e.names?.[i]||'Camera '+(i+1))}</span></div>`).join('')||'<div class="empty">'+icon('wave')+'<br>'+ (e.origin==='Synthetic'?'Synthetic signals':'Signals only')+' · No recording</div>'
 for(const v of videos()){
 v.onloadedmetadata=()=>{v.currentTime=frame/fps(e)}
 v.onerror=()=>{v.nextElementSibling.textContent+=' · playback unavailable'}
 }
 seek(start)
 panel()
}
const videos=()=>[...document.querySelectorAll('video')]
function stop(){
 playing=false
 cancelAnimationFrame(raf)
 videos().forEach(v=>v.pause())
 $('play').innerHTML=icon('play')
 $('play').ariaLabel='Play'
}
function seek(i,manual=true){
 if(manual){stop();document.querySelectorAll('.view.focus').forEach(v=>v.classList.remove('focus'))}
 document.querySelectorAll('.finding.active').forEach(el=>el.classList.remove('active'))
 frame=Math.min(current.frames-1,Math.max(0,Math.round(i)))
 const t=frame/fps(current)
 for(const v of videos())if(v.readyState&&(manual||Math.abs(v.currentTime-t)>.075))v.currentTime=t
 $('seek').value=frame
 $('seek').style.setProperty('--progress',100*frame/Math.max(1,current.frames-1)+'%')
 $('time').textContent=t.toFixed(2)+' / '+(current.frames/fps(current)).toFixed(2)+' s playback'
 $('frame').textContent='Frame '+frame+' / '+(current.frames-1)
 render()
}
function tick(){
 if(!playing)return
 const i=base+Math.floor((performance.now()-clock)*fps(current)*Number($('speed').value)/1000)
 if(i!==frame)seek(i,false)
 if(i>=current.frames)return stop()
 raf=requestAnimationFrame(tick)
}
function play(){
 if(playing)return stop()
 if(frame===current.frames-1)seek(0)
 playing=true
 base=frame
 clock=performance.now()
 for(const v of videos()){
 v.playbackRate=Number($('speed').value)
 v.play().catch(()=>{})
 }
 $('play').innerHTML=icon('pause')
 $('play').ariaLabel='Pause'
 tick()
}
$('play').onclick=play
$('speed').onchange=()=>{if(playing){stop();play()}}
$('seek').oninput=()=>seek(Number($('seek').value))
$('back').onclick=()=>seek(frame-1)
$('next').onclick=()=>seek(frame+1)
$('channel').onchange=render
document.onkeydown=ev=>{
 if(!current||$('modal').open||ev.target.matches('input,textarea,select,button'))return
 if(ev.key===' '){ev.preventDefault();play()}
 if(ev.key==='ArrowRight'||ev.key==='ArrowLeft')seek(frame+(ev.key==='ArrowRight'?1:-1))
}
function chart(canvas,series,cursor){
 const w=canvas.clientWidth,h=canvas.clientHeight,d=devicePixelRatio
 if(!w)return
 canvas.width=w*d;canvas.height=h*d
 const ctx=canvas.getContext('2d')
 ctx.scale(d,d)
 const vals=series.flatMap(s=>s.values).filter(finite)
 if(!vals.length){ctx.fillText('No finite samples',10,30);return}
 let lo=Math.min(...vals),hi=Math.max(...vals)
 const pad=(hi-lo)*.08||1
 lo-=pad;hi+=pad
 const x=t=>51+(w-67)*t,y=v=>10+(hi-v)/(hi-lo)*(h-38)
 ctx.font='11px system-ui';ctx.fillStyle='#798096'
 for(let i=0;i<=4;i++){
 const v=lo+i*(hi-lo)/4
 ctx.textAlign='right'
 ctx.fillText(Number(v.toPrecision(3)),44,y(v)+4,42)
 ctx.strokeStyle='#e8eaf1'
 ctx.beginPath();ctx.moveTo(x(0),y(v));ctx.lineTo(x(1),y(v));ctx.stroke()
 ctx.textAlign='center'
 ctx.fillText(cursor==null?25*i+'%':Math.round(i*(current.frames-1)/4),x(i/4),h-6)
 }
 series.forEach((s,j)=>{
 ctx.strokeStyle=colors[j];ctx.lineWidth=1.9;ctx.beginPath()
 let open=false
 s.values.forEach((v,i)=>{
 if(!finite(v)){open=false;return}
 const pos=x(i/Math.max(1,s.values.length-1))
 if(open)ctx.lineTo(pos,y(v))
 else{ctx.moveTo(pos,y(v));ctx.lineTo(pos+.7,y(v))}
 open=true
 })
 ctx.stroke()
 })
 if(cursor==null)return
 const pos=x(cursor/Math.max(1,current.frames-1))
 ctx.strokeStyle='#8890a8';ctx.lineWidth=1;ctx.setLineDash([4,3]);ctx.beginPath();ctx.moveTo(pos,5);ctx.lineTo(pos,h-23);ctx.stroke()
 series.forEach((s,j)=>{
 if(!finite(s.values[cursor]))return
 ctx.fillStyle=colors[j];ctx.beginPath();ctx.arc(pos,y(s.values[cursor]),3.5,0,2*Math.PI);ctx.fill()
 })
}
function render(){
 const series=['action','state','pred'].map((k,i)=>({label:['Action','State','Prediction'][i],values:current.data[k+'.'+$('channel').value]})).filter(s=>s.values)
 $('legend').innerHTML=series.map((s,i)=>`<span style="--color:${colors[i]}">${s.label} <b>${fmt(s.values[frame])}</b></span>`).join('')
 chart($('plot'),series,frame)
}
$('plot').onclick=e=>seek((e.offsetX-51)/($('plot').clientWidth-67)*(current.frames-1))
new ResizeObserver(()=>{if(current)render()}).observe($('plot'))
function panel(){
 const e=current,p=$('panel')
 $('total').textContent=e.findings.length
 if(tab==='details'){
 p.innerHTML=table([['Source',e.location||e.origin],['Robot',e.robot||'Unspecified'],['Task',e.task||'Unspecified'],['Frames',e.frames],['Recording FPS',e.recorded_fps||'Assumed '+e.rules.fps],['Cameras',e.names?.join(', ')||'None'],['CSV duration',fmt(e.duration_s)+' s'],['Check FPS',e.rules.fps],['License',e.license||'—']])+'<p>'+esc(channels(e).join(', '))+'</p>'+
 table(e.coverage.flatMap(c=>Object.entries(c.checks).map(([k,v])=>[c.name,k,v.status,(k==='blur'?(v.samples?.length||0)+' samples':(v.intervals||0)+' intervals')])))+
 (e.source?`<p><a href="${e.source}" target="_blank" rel="noreferrer">lerobot/svla_so101_pickplace ↗</a></p>`:'')
 }else if(tab==='eval'){
 p.innerHTML=e.pooled?'<p>Predictions vs logged actions · native units</p>'+table([['Signal','MAE','RMSE','Pairs'],...Object.entries(e.evaluation).concat([['Overall',e.pooled]]).map(([k,m])=>[k,fmt(m.mae),fmt(m.rmse),m.pairs])])+`<p>${e.pooled.excluded} invalid pairs excluded. Mean absolute error and root mean squared error across matching cells by row. No task success inference.</p>`:
 '<p>No predictions supplied. Import a CSV with matching action.name and pred.name columns. Synthetic episodes include example predictions.</p>'
 }else{
 p.innerHTML=''
 let offset=0
 function more(){
 $('more')?.remove()
 for(const f of e.findings.slice(offset,offset+50)){
 const b=document.createElement('button')
 b.className='finding'
 b.innerHTML=`<div class="row">${icon('alert')}<strong>${f.kind}</strong><span class="push">Frame ${f.video_frame??f.frame} ↗</span></div><small>${esc(f.signal)} · ${finite(f.time)?fmt(f.time)+' s':'time unavailable'}</small><small class="value">${esc(f.evidence)}</small><small>Rule · ${esc(f.threshold)}</small><small>${f.limitation}</small>`
 b.onclick=()=>{
 if(!f.camera&&e.data[f.signal]&&f.signal!=='timestamp')$('channel').value=f.signal.slice(f.signal.indexOf('.')+1)
 seek(f.frame)
 videos().forEach((v,i)=>{
 v.parentNode.classList.toggle('focus',!!f.camera&&e.names[i]===f.camera)
 if(f.camera&&finite(f.time)&&v.readyState)v.currentTime=Math.max(0,f.time)
 })
 if(document.querySelector('.player').getBoundingClientRect().top<0)
   document.querySelector('.player').scrollIntoView({block:'start'})
 p.querySelectorAll('button').forEach(el=>el.classList.toggle('active',el===b))
 }
 p.append(b)
 }
 offset+=50
 if(offset<e.findings.length){
 const b=document.createElement('button');b.id='more';b.textContent='Show more';b.onclick=more;p.append(b)
 }
 }
 const info=document.createElement('p')
 for(const c of e.coverage){
 const omitted=c.checks.video?.omitted
 if(omitted){
 const msg=document.createElement('p')
 msg.textContent=c.name+' · Showing first 50 timestamp anomalies. '+omitted+' more omitted.'
 p.append(msg)
 }
 }
 for(const u of e.unavailable){
 const box=document.createElement('div')
 box.className='notice'
 box.textContent=[u.camera,switches[u.rule]||u.rule,'Unavailable'].filter(Boolean).join(' · ')+' — '+u.reason
 p.append(box)
 }
 info.textContent=(e.status==='clear'?'No findings under current checks. ':e.status==='disabled'?'Checks disabled. ':'')+e.warning
 p.append(info);info.style.marginBottom='12px'
 more()
 }
 p.scrollTop=0
}
for(const b of document.querySelectorAll('.tabs button'))b.onclick=()=>{
 $(tab).classList.remove('active')
 tab=b.id;b.classList.add('active');panel()
}
function modal(title,html){
 if($('modal').open)$('modal').close()
 stop()
 $('modal').classList.remove('wide')
 $('dialogTitle').textContent=title
 $('content').innerHTML=html
 $('modal').showModal()
}
$('close').onclick=()=>$('modal').close()
const switches={missing:'Missing cells',nonfinite:'Non-finite values',jumps:'Signal changes',timing:'CSV timing & gaps',duration:'Episode duration',video:'Frame-drop evidence · video PTS',blur:'Possible camera blur'}
const numeric={fps:'Expected frames / second',step:'Maximum change per frame',gap:'Gap above × period',jitter:'Allowed jitter (%)',epsilon:'Duplicate tolerance (ms)',minimum:'Minimum (s)',maximum:'Maximum (s)',video_gap:'Gap above × period',sharpness:'Minimum variance'}
const defaults={fps:30,step:6,gap:2,jitter:25,epsilon:0,minimum:6,maximum:12,video_gap:1.5,sharpness:40,missing:1,nonfinite:1,jumps:1,timing:1,duration:0,video:0,blur:0}
function configure(targets){
 const num=k=>`<label>${numeric[k]}<input type="number" step="any" min="0" id="r-${k}" value="${rules[k]}"></label>`
 const rule=(k,keys=[],help='')=>`<div><label><strong>${switches[k]}</strong><input type="checkbox" id="r-${k}" ${rules[k]?'checked':''}></label><section id="options-${k}">${keys.map(num).join('')}${help?'<p>'+help+'</p>':''}</section></div>`
 modal('Quality checks',`<div class="row"><p>${targets.length} episodes · runs locally</p><button class="push" id="reset">Defaults</button></div>
 <div class="rules"><div>${num('fps')}<p>Used for CSV playback and expected video cadence.</p></div>
 ${rule('duration',['minimum','maximum'],'CSV span plus one expected frame period. Limits are inclusive.')}
 ${rule('timing',['gap','jitter','epsilon'])}
 ${rule('video',['video_gap'],'Checks decoded presentation timestamps. Gaps alone cannot confirm dropped frames.')}
 ${rule('jumps',['step'])}
 ${rule('blur',['sharpness'],'Laplacian variance on up to five 160 × 120 samples per camera. Low texture can mimic blur.')}
 ${rule('missing')}${rule('nonfinite')}</div>
 <button class="primary" id="apply">Run checks on ${targets.length} episodes</button>`)
 $('modal').classList.add('wide')
 function update(){
 for(const k in switches)$('options-'+k).hidden=!$('r-'+k).checked
 }
 for(const k in switches)$('r-'+k).onchange=update
 $('reset').onclick=()=>{
 for(const k in numeric)$('r-'+k).value=defaults[k]
 for(const k in switches)$('r-'+k).checked=!!defaults[k]
 update()
 }
 update()
 $('apply').onclick=async()=>{
 const next={}
 for(const k in numeric){
 const input=$('r-'+k)
 next[k]=input.closest('[hidden]')?defaults[k]:input.valueAsNumber
 }
 for(const k in switches)next[k]=Number($('r-'+k).checked)
 if(!Object.values(next).every(finite))return error('Enter a number for every threshold.')
 rules=await post({rules:next},'/rules')
 $('modal').close()
 await scan(targets)
 }
}
$('settings').onclick=()=>configure(items)
function makeLocal(title,file,videos,origin='Batch',errors=[]){
 return {title,file,videos,origin,names:videos.map(v=>v.name),errors,lazy:true,status:'pending'}
}
function addEpisodes(entries){
 items.unshift(...entries)
 $('filter').selectedIndex=0;$('search').value='';page=0;sorted=false;$('sort').classList.remove('active')
 $('modal').close()
 scan(entries)
}
let s3Mode=null
function s3Controls(){
 if(!s3Mode)return '<p>Optional · Start the portal with <code>serve --enable-s3</code> and an existing boto3 environment. For an offline demo use <code>serve --s3-fixture sample</code>.</p>'
 const fixture=s3Mode==='fixture'
 return `<p>${fixture?'Offline fixture · Reads only the selected local test directory.':'Read only · Uses the server’s existing AWS session. Preview lists the prefix and reads its manifest. S3 charges may apply.'}</p>
 <form id="s3form">
 <label>Bucket<input required id="bucket" maxlength="63" autocomplete="off" placeholder="robot-recordings" value="${fixture?'fixture':''}"></label>
 <label>Folder prefix<input required id="prefix" maxlength="1023" autocomplete="off" placeholder="collection/day-01/" value="${fixture?'episodes/':''}"></label>
 <button id="preview" type="submit">Preview prefix</button>
 </form>
 <div id="s3preview" aria-live="polite"></div>`
}
function bindS3(){
 const form=$('s3form')
 if(!form)return
 const box=$('s3preview')
 let revision=0
 form.oninput=()=>{revision++;box.replaceChildren();$('preview').disabled=false}
 form.onsubmit=async ev=>{
 ev.preventDefault()
 const rev=++revision,button=$('preview')
 button.disabled=true
 box.textContent='Listing files…'
 try{
 const data=await post({bucket:$('bucket').value.trim(),prefix:$('prefix').value.trim()},'/s3/preview')
 if(rev!==revision||!form.isConnected)return
 const valid=data.entries.filter(d=>!d.errors.length)
 const invalid=data.entries.length-valid.length
 const cameras=valid.reduce((n,d)=>n+d.views.length,0)
 box.innerHTML=`<strong>${valid.length} ready · ${cameras} cameras${invalid?' · '+invalid+' invalid':''}</strong>
 <p>${esc(data.location)}</p>`
 if(invalid){
 const issues=document.createElement('p')
 issues.className='notice'
 issues.textContent=data.entries.filter(d=>d.errors.length).slice(0,3).map(d=>d.title+' — '+d.errors.join(', ')).join(' · ')
 box.append(issues)
 }
 if(!valid.length)return
 const load=document.createElement('button')
 load.className='primary'
 load.textContent='Import and run checks'
 load.onclick=()=>addEpisodes(data.entries.map((d,batch)=>({
 title:d.title,origin:data.origin,location:data.location,names:d.views.map(v=>v.name),
 errors:d.errors,payload:{batch,collection:data.collection},lazy:true,status:'pending'
 })))
 box.append(load)
 }catch(err){
 if(rev===revision)box.textContent=err.message
 }finally{if(rev===revision)button.disabled=false}
 }
}

function importDialog(){
 modal('Import episodes',`<button id="folderBtn" class="primary" data-i="upload">${icon('upload')} Choose batch folder</button>
 <input hidden id="folder" type="file" webkitdirectory multiple>
 <p>One folder per episode with one CSV and named camera files such as left.mp4, right.mp4 and top.mp4. For custom paths, add manifest.csv at the root.</p>
 <details><summary>Single episode</summary>
 <p>One UTF-8 CSV up to 12 MB. <a href="/example.csv" download>Example CSV</a></p>
 <input id="csv" type="file" accept=".csv" aria-label="Episode CSV">
 <p>Optional recordings · filenames become camera names.</p>
 <input id="media" type="file" accept="video/*" multiple aria-label="Camera recordings">
 <button id="load" class="primary">Import episode</button></details>
 ${s3Mode?`<details id="remote"><summary>${s3Mode==='fixture'?'S3 · Offline fixture':'Amazon S3 · Read only'}</summary>${s3Controls()}</details>`:''}
 <p>Checks run locally. Notes stay in this browser.</p>`)
 if(s3Mode)bindS3()
 $('folderBtn').onclick=()=>$('folder').click()
 $('folder').onchange=async()=>{
 const files=new Map()
 for(const f of $('folder').files){
 const path=f.webkitRelativePath.split('/').slice(1).join('/')
 if(files.has(path))return error('Duplicate path '+path)
 files.set(path,f)
 }
 if(!files.size)return
 const manifest=await files.get('manifest.csv')?.text()
 const index=await post({paths:[...files.keys()],manifest},'/index')
 addEpisodes(index.map(d=>makeLocal(d.title,files.get(d.csv),d.views.map(v=>({name:v.name,file:files.get(v.path)})),'Batch',d.errors)))
 }
 $('load').onclick=()=>{
 const file=$('csv').files[0]
 if(!file)return error('Choose one episode CSV.')
 const videos=[...$('media').files].map(file=>({file,name:file.name.replace(/\.[^.]+$/,'').trim()}))
 if(videos.some(v=>!v.name||v.name.length>100)||new Set(videos.map(v=>v.name.toLowerCase())).size!==videos.length)return error('Camera names must be unique, 1–100 characters.')
 addEpisodes([makeLocal(file.name,file,videos,'Local CSV')])
 }
}
$('import').onclick=importDialog
async function probe(v){
 if(!rules.video&&!rules.blur)return {name:v.name,events:[],checks:{}}
 try{
 if(!v.file.size||v.file.size>2147483648)throw Error('Empty file or over 2 GiB.')
 // Reuse only successful results for this same browser File and rules.
 // Reading a slice checks that the selected snapshot is still accessible.
 const key=JSON.stringify([rules.video,rules.blur,rules.fps,rules.video_gap,rules.sharpness])
 if(v.cached?.key===key){
 await v.file.slice(0,1).arrayBuffer()
 return v.cached.result
 }
 const response=await fetch('/probe',{method:'POST',headers:{'X-Episode-Rules':JSON.stringify(rules)},body:v.file})
 const r=await response.json()
 if(!response.ok)throw Error(r.error)
 const result={...r,name:v.name}
 if(Object.values(r.checks).every(c=>c.status!=='unavailable'))v.cached={key,result}
 return result
 }catch(err){
 const checks={}
 for(const k of ['video','blur'])if(rules[k])checks[k]={status:'unavailable',reason:err.message}
 return {name:v.name,checks,events:[]}
 }
}
async function evaluate(e){
 if(e.errors?.length)throw Error(e.errors.join(' · '))
 const p=await payload(e)
 if(e.videos){
 p.views=[]
 for(const v of e.videos)p.views.push(await probe(v))
 }
 const r=await post({...p,rules,summary:!!e.lazy})
 if(e.lazy){
 const media=(e.videos||[]).map(v=>[v.name,v.file.name,v.file.size,v.file.lastModified])
 const identity=JSON.stringify([r.id,e.origin,e.title,media])
 const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(identity))
 r.reviewKey=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('')
 r.id=r.reviewKey
 }
 return r
}
function progress(){
 $('progress').hidden=!session.length
 const done=session.filter(e=>ready(e)||e.status==='invalid').length
 $('meter').max=session.length;$('meter').value=done
 $('runTitle').textContent=(running?'Checking ':done===session.length?'Checked ':'Stopped ')+done+' / '+session.length
 $('runStats').textContent=['flagged','unavailable','invalid'].map(s=>session.filter(e=>s==='unavailable'?e.unavailable?.length:e.status===s).length+' '+s).join('  ·  ')
 $('cancel').hidden=!running
 $('meter').hidden=!running
 $('settings').disabled=$('import').disabled=running
 if($('modal').open&&$('rows'))resultRows(running)
}
$('cancel').onclick=()=>{cancelled=true;$('cancel').textContent='Stopping…'}
async function scan(targets){
 if(running)return
 const previous=current,position=frame
 cancelled=false;running=true;session=[...targets]
 $('cancel').textContent='Stop'
 const focus=targets.includes(current)?current:null
 if(focus){
 stop();requestId++;$('workspace').hidden=true;current=null
 if(focus!==session[0]){
 session.splice(session.indexOf(focus),1);session.unshift(focus)
 }
 }
 for(const e of session){
 e.status='pending';e.unavailable=[];e.count=0;e.kinds=[];e.error='';e.coverage=[];e.duration_s=null
 if(e.lazy){delete e.data;delete e.findings;delete e.views}
 }
 progress();list()
 let index=0,last=0
 async function worker(){
 while(index<session.length&&!cancelled){
 const e=session[index++]
 e.status='running'
 try{
 const r=await evaluate(e)
 Object.assign(e,r)
 if(!e.lazy){delete e.count;delete e.kinds}
 if((!current&&(!focus||e===focus))||(current===previous&&!focus&&e===targets[0])){
 await openEpisode(e,e===focus?position:0)
 }
 }catch(err){e.status='invalid';e.error=err.message}
 if(performance.now()-last>300){progress();list(true);last=performance.now()}
 }
 }
 // A third worker for path-based scans hides process startup latency.
 // Browser file transfers stay at two to bound temporary disk usage.
 const workers=session.every(e=>e.payload?.batch!=null&&!e.payload.collection)?3:2
 await Promise.all(Array.from({length:workers},worker))
 running=false
 for(const e of session)if(e.status==='pending')e.status='stopped'
 progress();list()
 if(!current&&items.some(ready))await openEpisode(items.find(ready))
 if((!current||session.every(e=>e.status==='invalid'))&&!$('modal').open)results()
}
async function copyKept(){
 const kept=session.filter(e=>e.file&&ready(e)&&note(e).status==='Keep')
 if(!kept.length)return error('Mark imported episodes Keep before copying.')
 const button=$('copyKeep')
 button.disabled=true
 let copied=0
 try{
 const folder=await window.showDirectoryPicker({mode:'readwrite'})
 for await(const entry of folder.keys())throw Error('Choose an empty destination outside your input folder.')
 if(!confirm('Copy '+kept.length+' kept episodes with original CSVs and videos into '+folder.name+'? Files may contain private data.'))return
 const rows=['episode,csv,camera,video']
 async function write(dir,name,file){
 const handle=await dir.getFileHandle(name,{create:true})
 await file.stream().pipeTo(await handle.createWritable())
 }
 const quote=value=>'"'+value.replaceAll('"','""')+'"'
 for(const e of kept){
 const id='episode-'+String(copied+1).padStart(4,'0')
 const dir=await folder.getDirectoryHandle(id,{create:true})
 await write(dir,'signals.csv',e.file)
 const prefix=id+','+id+'/signals.csv,'
 if(!e.videos.length)rows.push(prefix+',')
 for(const [i,v] of e.videos.entries()){
 const suffix=v.file.name.match(/\.[a-z0-9]+$/i)?.[0]
 if(!suffix)throw Error('Missing recording extension')
 const name='view-'+i+suffix
 await write(dir,name,v.file)
 rows.push(prefix+quote(/^[=+@-]/.test(v.name)?'camera_'+v.name:v.name)+','+id+'/'+name)
 }
 copied++
 button.textContent='Copied '+copied+' / '+kept.length
 }
 await write(folder,'manifest.csv',new Blob([rows.join('\r\n')+'\r\n']))
 button.textContent='Copied '+copied+' episodes'
 }catch(err){
 button.textContent='Copy kept data'
 if(err.name!=='AbortError')error('Copy interrupted. Check partial files and retry in an empty folder. '+err.message)
 }finally{button.disabled=false}
}
function results(){
 resultPage=0
 if(!session.length)return importDialog()
 modal('Batch results',`<div class="row" id="summary"></div><div class="row"><input style="flex:1" id="query" type="search" placeholder="Episode, camera or finding…" aria-label="Search batch">
 <select id="scope" aria-label="Batch filter"><option>All episodes</option><option>With findings</option><option>Unavailable</option><option>Invalid</option><option>Possible blur</option><option>Video timestamp</option><option>Time gap</option><option>Duration</option><option>No findings</option><option>Stopped</option></select></div>
 <div id="rows"></div><div class="row"><button id="summaryExport">Export summary</button><button id="copyKeep">Copy kept data</button><button id="rp" aria-label="Previous results">‹</button><small id="rn"></small><button id="rf" aria-label="More results">›</button><button id="rerun" class="primary push">Configure checks</button></div>`)
 $('modal').classList.add('wide')
 $('query').oninput=$('scope').onchange=()=>{resultPage=0;resultRows()}
 $('rp').onclick=()=>{resultPage--;resultRows();$('rows').scrollTop=0}
 $('rf').onclick=()=>{resultPage++;resultRows();$('rows').scrollTop=0}
 $('rerun').onclick=()=>configure(session)
 $('copyKeep').hidden=!window.showDirectoryPicker||!session.some(e=>e.file)
 $('copyKeep').onclick=copyKept
 $('summaryExport').onclick=async()=>{
 const episodes=session.map(e=>({title:e.title,status:e.status,error:e.error,frames:e.frames,
 duration_s:e.duration_s,pooled:e.pooled,cameras:e.names,origin:e.origin,findings:count(e),kinds:kinds(e),
 coverage:e.coverage,unavailable:e.unavailable,decision:e.id&&note(e).status}))
 const summary=await post({rules,episodes},'/summary')
 download('batch-summary.json',JSON.stringify(summary,null,2))
 }
 resultRows()
}
let previousResults=''
function resultRows(background=false){
 const rows=$('rows')
 $('copyKeep').disabled=$('rerun').disabled=$('summaryExport').disabled=running
 $('summary').innerHTML=[$('runTitle').textContent,...$('runStats').textContent.split('  ·  ')].map(x=>'<span>'+x+'</span>').join('')
 const entries=session.filter(e=>matches(e,$('query').value,$('scope').value))
 const pages=Math.ceil(entries.length/50)
 resultPage=Math.max(0,Math.min(resultPage,pages-1))
 $('rp').disabled=!resultPage;$('rf').disabled=resultPage+1>=pages
 $('rn').textContent=entries.length?(resultPage*50+1)+'–'+Math.min(entries.length,resultPage*50+50)+' of '+entries.length:'0 matches'
 const visible=entries.slice(resultPage*50,resultPage*50+50)
 const stamp=JSON.stringify(visible.map(e=>[e.title,e.status,count(e),e.id]))
 if(background===true&&previousResults===stamp)return
 previousResults=stamp
 const top=rows.scrollTop
 rows.innerHTML='<button disabled class="head"><b>Episode</b><b>Status</b><b>Views</b><b>Secs</b><b>Review cues</b></button>'
 for(const e of visible){
 const b=document.createElement('button')
 const cues=[...kinds(e).map(k=>{const names=e.views?.filter(v=>v.events.some(f=>f.kind===k)).map(v=>v.name);return names?.length?k+' ('+names.join(', ')+')':k}),...(e.unavailable||[]).map(u=>(u.camera||'')+' '+u.rule+' unavailable')]
 b.innerHTML=`<strong>${esc(e.title)}</strong><span class="badge ${tone(e)}">${status(e)}</span><small>${e.names?.length||0}</small><small>${ready(e)?fmt(e.duration_s):'—'}</small><small>${esc(e.error||cues.join(' · ')||'—')}</small>`
 b.disabled=!ready(e)
 b.onclick=()=>{$('modal').close();openEpisode(e)}
 rows.append(b)
 }
 if(!entries.length)rows.insertAdjacentHTML('beforeend','<p>No matches</p>')
 rows.scrollTop=top
}
$('results').onclick=results

function download(filename,text){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([text],{type:'text/plain'}))
 a.download=filename
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}
$('export').onclick=()=>{
 if(!current)return results()
 modal('Export episode report','<p>Includes evidence, settings, evaluation and source details for '+esc(current.title)+'. Review before sharing.</p><label>Include private review notes<input type="checkbox" id="includeNotes"></label><button id="text">Download text</button><button id="json" class="primary">Download JSON</button>')
 for(const format of ['text','json'])$(format).onclick=async()=>{
 const e=current
 const r=await post({...await payload(e),views:e.views,rules:e.rules,annotation:$('includeNotes').checked?note(e):{status:note(e).status},format},'/export')
 download(e.title+'-report.'+(format==='text'?'txt':'json'),r.text)
 $('modal').close()
 }
}
$('compare').onclick=()=>{
 if(!items.some(e=>e!==current&&ready(e)))return error('Two checked episodes are needed for comparison.')
 modal('Compare episodes','<select id="other" aria-label="Other episode">'+items.map((e,i)=>e===current||!ready(e)?'':`<option value="${i}">${esc(e.title)}</option>`).join('')+'</select><div id="stats"></div><select id="shared" aria-label="Shared signal"></select><canvas id="overlay"></canvas><p>Purple · current episode. Teal · comparison. Horizontal axis shows relative frame progress, without task alignment.</p>')
 async function update(){
 const other=$('other').value
 const pair=[current,await detail(items[other])]
 if(!$('other')||$('other').value!==other)return
 $('stats').innerHTML=table([['Episode',...pair.map(e=>e.title)],...Object.entries({'Frames':e=>e.frames,'Duration (s)':e=>durationLabel(e),'Findings':e=>e.findings.length,'Flagged frames':e=>(100*new Set(e.findings.map(f=>f.frame)).size/e.frames).toFixed(1)+'%','MAE':e=>fmt(e.pooled?.mae),'RMSE':e=>fmt(e.pooled?.rmse)}).map(([k,fn])=>[k,...pair.map(fn)])])
 const keys=Object.keys(current.data).filter(k=>k!=='timestamp'&&pair[1].data[k])
 $('shared').innerHTML=keys.length?keys.map(k=>'<option>'+esc(k)+'</option>').join(''):'<option>No shared channel</option>'
 $('overlay').hidden=!keys.length
 $('shared').onchange=()=>chart($('overlay'),pair.map(e=>({values:e.data[$('shared').value]})))
 if(keys.length)$('shared').onchange()
 }
 $('other').onchange=update;update()
}
async function init(){
 const catalog=await (await fetch('/catalog')).json()
 s3Mode=catalog.s3
 if(!s3Mode)Array.from($('filter').options).find(o=>o.text==='S3')?.remove()
 rules=catalog.rules
 if(catalog.entries.length){
 const descriptors=catalog.entries.map((d,batch)=>({title:d.title,origin:'Batch',names:d.views.map(v=>v.name),errors:d.errors,payload:{batch},lazy:true}))
 $('workspace').hidden=true
 addEpisodes(descriptors)
 }else{
 const es=await (await fetch('/library')).json()
 items=es.map((e,index)=>({...e,payload:{index}}))
 select(items[0])
 }
}
init()
