import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests
app = Flask(__name__)

HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:20}
.tools{display:flex;gap:8px;padding:8px;background:#15102a}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:8px 16px;border-radius:20px}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:96%;padding:10px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}.bot{background:#252040}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px;border:1px solid #444}
.video-wrap iframe{width:100%;height:100%;border:none}
.video-actions{display:flex;gap:8px;margin-top:8px}
.mini-btn{background:#1f1a3a;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:10px;font-size:13px}
.netflix-card{position:relative;width:100%;height:230px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #3a2d70}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.8) 0%, transparent 55%)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:68px;height:68px;background:rgba(124,58,237,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:32px;border:3px solid white}
.cinema{position:fixed!important;top:0;left:0;right:0;bottom:0;z-index:100;background:black!important;padding:0!important;max-width:100%!important;border-radius:0!important}
.cinema .video-wrap{height:100vh;border-radius:0}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed;z-index:30}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style></head><body>
<div class="header"><b>NOVA V31</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools">
<button class="tool-btn" onclick="setTool('youtube')">▶️ YouTube</button>
<button class="tool-btn" onclick="setTool('vikingo')">🪓 Vikingo</button>
</div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none">📷</button>
<input id="txt" type="text" placeholder="Buscar God of War..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 16px;border:none">></button>
</div>
<script>
let archivoBase64=null, modo='youtube';
function setTool(t){ modo=t; addMsg('Modo '+t,'bot'); }
function subirFoto(input){ const f=input.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg('Foto cargada','user',null,null,e.target.result); }; r.readAsDataURL(f); }
function toggleCine(btn){ const msg=btn.closest('.msg'); msg.classList.toggle('cinema'); btn.innerText=msg.classList.contains('cinema')?'✕ Salir':'🎬 Cine'; }
function fullScreen(btn){ const wrap=btn.closest('.msg').querySelector('.video-wrap'); if(wrap.requestFullscreen) wrap.requestFullscreen(); }
function addMsg(text,who,videoId=null,videos=null,img=null){
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){
    const wrap=document.createElement('div'); wrap.className='video-wrap';
    wrap.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'?cc_load_policy=1&hl=es&modestbranding=1&rel=0" allowfullscreen allow="fullscreen"></iframe>';
    d.appendChild(wrap);
    const act=document.createElement('div'); act.className='video-actions';
    act.innerHTML='<button class="mini-btn" onclick="toggleCine(this)">🎬 Cine</button><button class="mini-btn" onclick="fullScreen(this)">⛶ Full</button>';
    d.appendChild(act);
  }
  if(videos){
    videos.forEach(v=>{
      const card=document.createElement('div'); card.className='netflix-card';
      card.innerHTML='<img src="https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>';
      card.onclick=()=>addMsg('Reproduciendo','bot',v.id);
      d.appendChild(card);
    });
  }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight); localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return;
  addMsg(t||'Generar','user',null,null,archivoBase64);
  document.getElementById('txt').value='';
  let endpoint = modo==='vikingo' ? '/api/generate' : '/api/youtube';
  const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:archivoBase64})});
  const data=await r.json(); addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null); archivoBase64=null;
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script></body></html>
"""
def buscar_youtube(q):
    try:
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(q)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        uniq=[]; s=set()
        for i in ids:
            if i not in s:
                s.add(i); uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i} for i in uniq]
    except: return []

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.json; p=d.get("prompt","vikingo god of war")
    try:
        url=f"https://image.pollinations.ai/prompt/{requests.utils.quote(p+', viking warrior cinematic ultra detailed 8k')}?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            b64=f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
            return jsonify({"text":f"Vikingo: {p}","image":b64})
    except: pass
    return jsonify({"text":f"Vikingo: {p}","image":None})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.json; prompt=d.get("prompt","")
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m: return jsonify({"text":f"Reproduciendo","videoId":m.group(1)})
    if prompt.strip()!="":
        res=buscar_youtube(prompt)
        if res: return jsonify({"text":f"{len(res)} videos","videos":res})
    return jsonify({"text":"Escribí qué buscar"})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))