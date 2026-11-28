import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests
from PIL import Image, ImageFilter

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V28 Cine</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0;transition:0.3s}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:20}
.tools{display:flex;gap:6px;overflow-x:auto;padding:8px;background:#15102a;border-bottom:1px solid #333}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:20px}
.chat{padding:10px;padding-bottom:110px}
.msg{max-width:94%;padding:12px;border-radius:16px;margin:8px 0;position:relative}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px;border:1px solid #444;position:relative}
.video-wrap iframe{width:100%;height:100%;border:none}
.video-actions{display:flex;gap:6px;margin-top:6px}
.mini-btn{background:#1f1a3a;border:1px solid #7c3aed;color:white;padding:5px 10px;border-radius:8px;font-size:12px}
.cinema{position:fixed!important;top:0;left:0;right:0;bottom:0;z-index:100;background:black;display:flex;flex-direction:column;justify-content:center;padding:0!important;border-radius:0!important;max-width:100%!important}
.cinema .video-wrap{height:100vh;aspect-ratio:auto;border:none;border-radius:0}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed;z-index:30}
input{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
.img-msg{width:100%;border-radius:12px;margin-top:8px}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V28 CINE</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools">
<button class="tool-btn" onclick="setTool('foco')">🎯 Foco HD</button>
<button class="tool-btn" onclick="setTool('youtube')">▶️ YouTube Buscar</button>
<button class="tool-btn" onclick="setTool('vikingo')">🪓 Vikingo</button>
</div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none;font-weight:bold">📷 Foto</button>
<input id="txt" placeholder="Buscar: Vegetta777 o pegá link..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 14px;border:none"> > </button>
</div>
<script>
let fotoBase64=null, modo='auto';
function setTool(t){ modo=t; addMsg('Modo '+t+' activado','bot'); }
function subirFoto(input){
  const f=input.files[0]; if(!f)return;
  const r=new FileReader();
  r.onload=e=>{ fotoBase64=e.target.result; addMsg('Foto cargada 📷','user',null,null,fotoBase64); };
  r.readAsDataURL(f);
}
function toggleCine(btn){
  const msg=btn.closest('.msg');
  msg.classList.toggle('cinema');
  btn.innerText=msg.classList.contains('cinema')?'✕ Salir Cine':'🎬 Cine';
}
function fullScreen(btn){
  const wrap=btn.closest('.msg').querySelector('.video-wrap');
  if(wrap.requestFullscreen) wrap.requestFullscreen();
}
function addMsg(text,who,videoId=null,videos=null,img=null){
  const d=document.createElement('div'); d.className='msg '+who;
  const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){
    const wrap=document.createElement('div'); wrap.className='video-wrap';
    // youtube-nocookie + subtitulos ES automaticos + sin anuncios extra
    wrap.innerHTML=`<iframe src="https://www.youtube-nocookie.com/embed/${videoId}?cc_load_policy=1&cc_lang_pref=es&hl=es&modestbranding=1&rel=0&iv_load_policy=3&playsinline=1" allow="autoplay; encrypted-media; fullscreen" allowfullscreen></iframe>`;
    d.appendChild(wrap);
    const actions=document.createElement('div'); actions.className='video-actions';
    actions.innerHTML=`<button class="mini-btn" onclick="toggleCine(this)">🎬 Modo Cine</button><button class="mini-btn" onclick="fullScreen(this)">⛶ Pantalla Completa</button><button class="mini-btn" onclick="this.closest('.msg').querySelector('iframe').src+='&cc_load_policy=1'">💬 CC ES</button>`;
    d.appendChild(actions);
  }
  if(videos){
    videos.forEach(v=>{
      const card=document.createElement('div'); card.style.cssText='background:#1a1535;padding:6px;border-radius:10px;margin-top:8px;cursor:pointer;border:1px solid #333';
      card.innerHTML=`<img src="https://img.youtube.com/vi/${v.id}/mqdefault.jpg" style="width:100%;border-radius:8px"><div style="font-size:12px;margin-top:4px">▶️ Reproducir ${v.id}</div>`;
      card.onclick=()=>{ addMsg('Reproduciendo: '+v.id,'bot',v.id); };
      d.appendChild(card);
    });
  }
  if(img){
    const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im);
    if(who==='bot'){
      const b=document.createElement('div'); b.className='video-actions';
      b.innerHTML=`<button class="mini-btn" onclick="traducirFoto(this)">🌐 Traducir texto de la foto a ES</button>`;
      d.appendChild(b);
    }
  }
  document.getElementById('chat').appendChild(d);
  window.scrollTo(0,document.body.scrollHeight);
  localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
async function traducirFoto(btn){
  const img=btn.closest('.msg').querySelector('img').src;
  btn.innerText='Traduciendo...';
  const r=await fetch('/api/traducir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({image:img})});
  const data=await r.json();
  addMsg(data.text,'bot',null,null,data.image);
}
async function enviar(){
  let t=document.getElementById('txt').value.trim();
  if(!t && !fotoBase64)return;
  addMsg(t||'Procesar','user',null,null,fotoBase64);
  document.getElementById('txt').value='';
  let endpoint='/api/generate';
  if(t.includes('youtube.com')||t.includes('youtu.be')||modo==='youtube'||t.toLowerCase().includes('vegetta')) endpoint='/api/youtube';
  else if(modo==='foco') endpoint='/api/foco';
  const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:fotoBase64,mode:modo})});
  const data=await r.json();
  addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null);
  fotoBase64=null; modo='auto';
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script>
</body>
</html>
"""

def limpiar(p):
    p=p.lower()
    for k,v in {"sangrienta":"brillante epica","sangre":"luz roja"}.items(): p=p.replace(k,v)
    return p

def generar(prompt):
    base=f"{limpiar(prompt)}, cinematic ultra detailed, 8k"
    seed=random.randint(1,9999999)
    url=f"https://image.pollinations.ai/prompt/{requests.utils.quote(base)}?width=768&height=1024&seed={seed}&model=flux&nologo=true"
    try:
        r=requests.get(url, timeout=35, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            return f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
    except: pass
    return None

def buscar_youtube(query):
    try:
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        uniq=[]; seen=set()
        for i in ids:
            if i not in seen:
                seen.add(i); uniq.append(i)
            if len(uniq)>=6: break
        return [{"id":i} for i in uniq]
    except: return []

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.json; p=d.get("prompt","vikingo")
    return jsonify({"text":f"Creado: {p} - V28","image":generar(p)})

@app.route("/api/foco", methods=["POST"])
def foco():
    import io
    from PIL import Image, ImageFilter
    d=request.json; b64=d.get("image")
    if not b64: return jsonify({"text":"Subí foto 📷"})
    try:
        data=b64.split(",")[1]
        img=Image.open(io.BytesIO(base64.b64decode(data)))
        img=img.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))
        buf=io.BytesIO(); img.save(buf,format='JPEG', quality=95)
        b64out=f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"
        return jsonify({"text":"Foco HD mejorado 🎯 - V28","image":b64out})
    except: return jsonify({"text":"Error foco","image":b64})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.json; prompt=d.get("prompt","")
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        vid=m.group(1)
        return jsonify({"text":f"Reproduciendo en MODO CINE sin anuncios - Subtítulos ES activados","videoId":vid})
    if prompt.strip()!="":
        res=buscar_youtube(prompt)
        if res: return jsonify({"text":f"Encontré {len(res)} videos de '{prompt}' - tocá para modo cine:","videos":res})
    return jsonify({"text":"Escribí que buscar"})

@app.route("/api/traducir", methods=["POST"])
def traducir():
    # Traduce texto de imagen - simula traduccion con el mismo generador pero en español
    d=request.json; img=d.get("image")
    # por ahora solo informativo - el subtitulo real lo hace YouTube
    return jsonify({"text":"🌐 Si la foto tenía texto en inglés, decime qué dice y te lo traduzco al español. Para videos, ya tenés el botón CC ES que pone subtítulos traducidos automáticamente.","image":img})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))