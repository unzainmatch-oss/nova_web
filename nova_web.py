import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V30 Netflix</title>
<style>
body{background:#080510;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#0f0a1f;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:20}
.tools{display:flex;gap:6px;overflow-x:auto;padding:8px;background:#15102a}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:20px;white-space:nowrap}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:94%;padding:12px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#15102a;border:1px solid #222}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px;border:1px solid #444}
.video-wrap iframe,.video-wrap video{width:100%;height:100%;border:none}
.video-actions{display:flex;gap:6px;margin-top:6px;flex-wrap:wrap}
.mini-btn{background:#1f1a3a;border:1px solid #7c3aed;color:white;padding:5px 10px;border-radius:8px;font-size:12px}
/* NETFLIX STYLE */
.netflix-row{margin-top:12px}
.netflix-card{position:relative;width:100%;height:220px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #2a2450;box-shadow:0 8px 20px rgba(0,0,0,0.6);transition:0.2s}
.netflix-card:active{transform:scale(0.98)}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.95) 10%, rgba(0,0,0,0.4) 50%, rgba(0,0,0,0.1) 100%)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:64px;height:64px;background:rgba(124,58,237,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:28px;backdrop-filter:blur(4px);border:2px solid white}
.netflix-info{position:absolute;bottom:0;left:0;right:0;padding:12px}
.netflix-title{font-weight:bold;font-size:15px;text-shadow:0 2px 4px black}
.netflix-sub{font-size:11px;opacity:0.7;margin-top:2px}
.cinema{position:fixed!important;top:0;left:0;right:0;bottom:0;z-index:100;background:black!important;padding:0!important;max-width:100%!important;border-radius:0!important}
.cinema .video-wrap{height:100vh;border-radius:0}
.eq-panel{background:#111;display:flex;gap:8px;padding:8px;border-radius:8px;margin-top:6px}
.eq-panel label{font-size:10px;display:flex;flex-direction:column;align-items:center}
.eq-panel input{height:80px}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed;z-index:30}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
.img-msg{width:100%;border-radius:12px;margin-top:8px}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V30 NETFLIX</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools">
<button class="tool-btn" onclick="setTool('foco')">🎯 Foco HD</button>
<button class="tool-btn" onclick="setTool('youtube')">▶️ YouTube</button>
<button class="tool-btn" onclick="setTool('video')">🎬 Video + EQ</button>
<button class="tool-btn" onclick="setTool('vikingo')">🪓 Vikingo</button>
</div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*,video/*" style="display:none" onchange="subirArchivo(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none;font-weight:bold">📷</button>
<input id="txt" type="text" placeholder="Buscar: Vegetta777..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 14px;border:none"> > </button>
</div>
<script>
let archivoBase64=null, tipoArchivo=null, modo='auto';
function setTool(t){ modo=t; addMsg('Modo '+t+' activado','bot'); }
function subirArchivo(input){
  const f=input.files[0]; if(!f)return; tipoArchivo=f.type;
  const r=new FileReader();
  r.onload=e=>{ archivoBase64=e.target.result; addMsg(f.type.startsWith('video')?'Video local cargado 🎬':'Foto cargada 📷','user',null,null,f.type.startsWith('video')?null:e.target.result,f.type.startsWith('video')?e.target.result:null); };
  r.readAsDataURL(f);
}
function toggleCine(btn){ const msg=btn.closest('.msg'); msg.classList.toggle('cinema'); btn.innerText=msg.classList.contains('cinema')?'✕ Salir Cine':'🎬 Cine'; }
function fullScreen(btn){ const wrap=btn.closest('.msg').querySelector('.video-wrap'); if(wrap.requestFullscreen) wrap.requestFullscreen(); }
function addMsg(text,who,videoId=null,videos=null,img=null,videoSrc=null){
  const d=document.createElement('div'); d.className='msg '+who;
  const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){
    const wrap=document.createElement('div'); wrap.className='video-wrap';
    wrap.innerHTML=`<iframe src="https://www.youtube-nocookie.com/embed/${videoId}?cc_load_policy=1&cc_lang_pref=es&hl=es&modestbranding=1&rel=0" allow="autoplay; encrypted-media; fullscreen" allowfullscreen></iframe>`;
    d.appendChild(wrap);
    const actions=document.createElement('div'); actions.className='video-actions';
    actions.innerHTML=`<button class="mini-btn" onclick="toggleCine(this)">🎬 Modo Cine</button><button class="mini-btn" onclick="fullScreen(this)">⛶ Full</button>`;
    d.appendChild(actions);
  }
  if(videos){
    const row=document.createElement('div'); row.className='netflix-row';
    videos.forEach((v,i)=>{
      const card=document.createElement('div'); card.className='netflix-card';
      card.innerHTML=`<img src="https://img.youtube.com/vi/${v.id}/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div><div class="netflix-info"><div class="netflix-title">Video ${i+1} • ${v.id}</div><div class="netflix-sub">Tocá para reproducir en modo cine • Nova Netflix</div></div>`;
      card.onclick=()=>addMsg('Reproduciendo en Netflix Style: '+v.id,'bot',v.id);
      row.appendChild(card);
    });
    d.appendChild(row);
  }
  if(img){ const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im); }
  if(videoSrc){
    const wrap=document.createElement('div'); wrap.className='video-wrap';
    const vid=document.createElement('video'); vid.controls=true; vid.playsInline=true; vid.src=videoSrc; wrap.appendChild(vid); d.appendChild(wrap);
    const eq=document.createElement('div'); eq.className='eq-panel';
    eq.innerHTML=`<label>Bass<input type="range" min="-20" max="20" value="0" data-type="bass"></label><label>Mid<input type="range" min="-20" max="20" value="0" data-type="mid"></label><label>Treble<input type="range" min="-20" max="20" value="0" data-type="treble"></label><button class="mini-btn" onclick="toggleCine(this)">🎬 Cine</button>`;
    d.appendChild(eq);
    setTimeout(()=>initEQ(vid, eq),500);
  }
  document.getElementById('chat').appendChild(d);
  window.scrollTo(0,document.body.scrollHeight);
  localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
function initEQ(video, panel){
  try{
    const ctx=new (window.AudioContext||window.webkitAudioContext)();
    const src=ctx.createMediaElementSource(video);
    const bass=ctx.createBiquadFilter(); bass.type='lowshelf'; bass.frequency.value=200;
    const mid=ctx.createBiquadFilter(); mid.type='peaking'; mid.frequency.value=1000;
    const treble=ctx.createBiquadFilter(); treble.type='highshelf'; treble.frequency.value=3000;
    src.connect(bass); bass.connect(mid); mid.connect(treble); treble.connect(ctx.destination);
    panel.querySelectorAll('input').forEach(s=>{ s.oninput=()=>{ const v=parseFloat(s.value); if(s.dataset.type==='bass') bass.gain.value=v; if(s.dataset.type==='mid') mid.gain.value=v; if(s.dataset.type==='treble') treble.gain.value=v; if(ctx.state==='suspended') ctx.resume(); }; });
  }catch(e){}
}
async function enviar(){
  let t=document.getElementById('txt').value.trim();
  if(!t && !archivoBase64)return;
  addMsg(t||'Procesar','user',null,null,archivoBase64 && !tipoArchivo?.startsWith('video')?archivoBase64:null,null,archivoBase64 && tipoArchivo?.startsWith('video')?archivoBase64:null);
  document.getElementById('txt').value='';
  let endpoint='/api/generate';
  if(t.includes('youtube.com')||t.includes('youtu.be')||modo==='youtube'||t.toLowerCase().includes('vegetta')) endpoint='/api/youtube';
  else if(modo==='foco') endpoint='/api/foco';
  if(archivoBase64 && tipoArchivo?.startsWith('video')){ archivoBase64=null; tipoArchivo=null; return; }
  const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:archivoBase64})});
  const data=await r.json();
  addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null,null);
  archivoBase64=null; tipoArchivo=null; modo='auto';
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script>
</body>
</html>
"""

def buscar_youtube(query):
    import requests, re
    try:
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        uniq=[]; seen=set()
        for i in ids:
            if i not in seen:
                seen.add(i); uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i} for i in uniq]
    except: return []

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    import random, base64, requests
    d=request.json; p=d.get("prompt","vikingo")
    try:
        url=f"https://image.pollinations.ai/prompt/{requests.utils.quote(p+', cinematic ultra detailed, 8k')}?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status