'use strict'
const clip = document.getElementById('clip')
const motion = document.getElementById('motion')
const still = matchMedia('(prefers-reduced-motion: reduce)')
const record = document.getElementById('record')
const clock = document.getElementById('clock')
const trace = document.getElementById('trace')
let available = false
let allowPlayback = !still.matches
let poster = false
let samples = []
let locations = []

function updateFrame(){
  if (!available || clip.readyState < 2) return
  const frame = Math.min(302, Math.floor(clip.currentTime * 30))
  clock.textContent = 'F ' + String(frame).padStart(3,'0') + ' / 302'
  if (!samples.length) return
  trace.hidden = false
  document.getElementById('value').textContent = samples[frame].toFixed(2)
  document.getElementById('cursor').setAttribute('transform','translate('+(530*frame/302)+' 0)')
  document.getElementById('point').setAttribute('cy',locations[frame])
}

function showMedia(visible){
  clip.hidden = !visible
  document.querySelector('.caption').hidden = !visible
  document.querySelector('.hud').hidden = !visible
  document.getElementById('credit').hidden = !visible
  record.textContent = visible ? (available && clip.readyState >= 2 ? 'Recorded episode 000' : 'Still from episode 000') : 'Robot arm illustration'
}

function control(){
  const paused = clip.paused
  const label = (paused ? 'Play' : 'Pause')+' demonstration'
  motion.title = label
  motion.setAttribute('aria-label',label)
  motion.querySelector('path').setAttribute('d',paused?'M5 3L17 10 5 17Z':'M5 3h3v14H5zM12 3h3v14h-3z')
}

async function sync(){
  if(!available || !allowPlayback || document.hidden){
    clip.pause()
    return
  }
  if(!clip.hasAttribute('src')) clip.src = '/sample/0-side.mp4'
  try { await clip.play() } catch { control() }
}
motion.onclick = ()=>{
  allowPlayback = clip.paused
  sync()
}
clip.onplay = clip.onpause = control
clip.onloadeddata = ()=>{showMedia(true);updateFrame()}
clip.ontimeupdate = updateFrame
clip.onerror = ()=>{
  available = false
  motion.hidden = trace.hidden = true
  clock.textContent = 'SO101'
  if(poster){
    clip.removeAttribute('src')
    clip.load()
  }
  showMedia(poster)
}
still.addEventListener('change',()=>{
  if(still.matches){allowPlayback=false;sync()}
})
document.addEventListener('visibilitychange',sync)
window.addEventListener('pagehide',()=>clip.pause())
window.addEventListener('pageshow',sync)

async function start(){
  const data = await (await fetch('/demo')).json()
  if(data.lift?.length===303){
    samples = data.lift
    const max = Math.max(...samples), span = max-Math.min(...samples)||1
    locations = samples.map(v=>6+41*(max-v)/span)
    document.getElementById('signal').setAttribute('points',locations.map((v,i)=>530*i/302+','+v).join(' '))
  }
  if(data.poster){
    const image = new Image()
    image.src = '/static/robot-poster.jpg'
    try {await image.decode();clip.poster=image.src;poster=true} catch { /* keep the illustration */ }
  }
  available = data.video && !!clip.canPlayType('video/mp4')
  showMedia(poster)
  motion.hidden = !available
  control()
  sync()
}
start().catch(()=>showMedia(false))
