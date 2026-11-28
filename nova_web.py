import os, base64, io, random, time, re
from flask import Flask, request, jsonify, render_template_string
import requests
from PIL import Image, ImageFilter, ImageEnhance

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V27</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:6px;overflow-x:auto;padding:8px;background:#15102a;border-bottom:1px solid #333}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:20px}
.chat{padding:10px;padding-bottom:110px}
.msg{max-width:94%;padding:12px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040}
.img-msg{width:100%;border-radius:12px;margin-top:8px}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px;border:1px solid #444}
.video-wrap iframe{width:100%;height:100%;border:none}
.video-card{background:#1a1535;padding:8px;border-radius:12px;margin-top:8px;cursor:pointer;border:1px solid #333}
.video-card img{width:100%;border-radius:8px}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V27 BUSCADOR</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools">
<button class="tool-btn" onclick="setTool('foco')">🎯 Foco HD</button>
<button class="tool-btn" onclick="setTool('youtube')">▶️ YouTube Buscar</button>
<button class="tool-btn" onclick="setTool('vikingo')">🪓 Vikingo</button>
<button class="tool-btn" onclick="setTool('anime')">✨ Anime</button>
</div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none;font-weight:bold">📷 Foto</button>
<input id="txt" placeholder="Pegá link o escribí: Vegetta777..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 14px;border:none"> > </button>
</div>
<script>
let fotoBase64=null, modo='auto';
function setTool(t){ modo=t; if(t==='youtube') document.getElementById('txt').placeholder='Escribí para buscar: ej Vegetta777'; addMsg('Modo '+t+' activado','bot'); }
function subirFoto(input){
  const f=input.files[0]; if(!f)return;
  const r=new FileReader();
  r.onload=e=>{ fotoBase64=e.target.result; addMsg('Foto cargada 📷','user',null,null,fotoBase64); };
  r.readAsDataURL(f);
}
function addMsg(text,who,videoId=null,videos=null,img=null){
  const d=document.createElement('div'); d.className='msg '+who;
  const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){
    const wrap=document.createElement('div'); wrap.className='video-wrap';
    wrap.innerHTML=`<iframe src="https://www.youtube.com/embed/${videoId}?autoplay=0" allow="autoplay; encrypted-media" allowfullscreen></iframe>`;
    d.appendChild(wrap);
  }
  if(videos){
    videos.forEach(v=>{
      const card=document.createElement('div'); card.className='video-card';
      card.innerHTML=`<img src="https://img.youtube.com/vi/${v.id}/mqdefault.jpg"><div style="padding:4px">${v.id}</div>`;
      card.onclick=()=>{ addMsg('Reproduciendo: '+v.id,'bot',v.id); };
      d.appendChild(card);
    });
  }
  if(img){ const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d);
  window.scrollTo(0,document.body.scrollHeight);
  localStorage.setItem('chat',document.getElementById('chat').innerHTML);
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
    for k,v in {"sangrienta":"brillante epica","sangriento":"epico"}.items(): p=p.replace(k,v)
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

def mejorar_foco(b64img):
    try:
        data=b64img.split(",")[1]
        img=Image.open(io.BytesIO(base64.b64decode(data)))
        img=img.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))
        buf=io.BytesIO(); img.save(buf,format='JPEG', quality=95)
        return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"
    except: return b64img

def buscar_youtube(query):
    try:
        # Busca sin API key - scraping ligero
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        # quita duplicados manteniendo orden
        vistos=[]; uniq=[]
        for i in ids:
            if i not in vistos:
                vistos.append(i); uniq.append(i)
            if len(uniq)>=6: break
        return [{"id":i} for i in uniq]
    except Exception as e:
        print("search fail", e)
        return []

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.json; p=d.get("prompt","vikingo")
    return jsonify({"text":f"Creado: {p} - V27","image":generar(p)})

@app.route("/api/foco", methods=["POST"])
def foco():
    d=request.json; b64=d.get("image")
    if not b64: return jsonify({"text":"Subí foto para foco 📷"})
    return jsonify({"text":"Foco HD mejorado 🎯","image":mejorar_foco(b64)})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.json; prompt=d.get("prompt","")
    # 1. Si es LINK directo
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        vid=m.group(1)
        return jsonify({"text":f"Reproduciendo link: {vid}","videoId":vid,"image":None})
    # 2. Si es BUSQUEDA tipo Vegetta777
    if prompt.strip()!="":
        resultados=buscar_youtube(prompt)
        if resultados:
            return jsonify({"text":f"Encontré {len(resultados)} videos de '{prompt}' - tocá para reproducir:","videos":resultados,"videoId":None})
    return jsonify({"text":"Escribí que buscar, ej: Vegetta777 dios de la guerra, o pegá un link"})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))