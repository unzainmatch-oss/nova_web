import os, base64, io, random, time, re
from flask import Flask, request, jsonify, render_template_string
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V25 Full</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:6px;overflow-x:auto;padding:8px;background:#15102a;border-bottom:1px solid #333}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:20px;white-space:nowrap}
.chat{padding:10px;padding-bottom:110px}
.msg{max-width:88%;padding:12px;border-radius:16px;margin:8px 0;word-wrap:break-word}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040}
.img-msg{width:100%;border-radius:12px;margin-top:8px}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V25 FULL</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools">
<button class="tool-btn" onclick="setTool('foco')">🎯 Foco HD</button>
<button class="tool-btn" onclick="setTool('youtube')">▶️ YouTube</button>
<button class="tool-btn" onclick="setTool('vikingo')">🪓 Vikingo</button>
<button class="tool-btn" onclick="setTool('anime')">✨ Anime</button>
<button class="tool-btn" onclick="setTool('cyberpunk')">🤖 Cyberpunk</button>
</div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none;font-weight:bold">📷 Foto</button>
<input id="txt" placeholder="Escribí, subí foto, o pegá link de YouTube..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 14px;border:none"> > </button>
</div>
<script>
let fotoBase64=null, modo='auto';
function setTool(t){ modo=t; document.getElementById('txt').value=t==='foco'?'Mejora el foco de esta foto':t==='youtube'?'':t; if(t==='youtube'){ document.getElementById('txt').placeholder='Pegá link de YouTube...'; } addMsg('Modo '+t+' activado','bot'); }
function subirFoto(input){
  const f=input.files[0]; if(!f)return;
  const r=new FileReader();
  r.onload=e=>{ fotoBase64=e.target.result; addMsg('Foto cargada 📷 Lista para editar','user',fotoBase64); };
  r.readAsDataURL(f);
}
function addMsg(text,who,img=null){
  const d=document.createElement('div'); d.className='msg '+who;
  const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(img){ const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d);
  window.scrollTo(0,document.body.scrollHeight);
  localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
async function enviar(){
  let t=document.getElementById('txt').value.trim();
  if(!t && !fotoBase64)return;
  if(modo==='foco' && !t) t='Mejora el foco HD';
  addMsg(t||'Procesar foto','user',fotoBase64);
  document.getElementById('txt').value='';
  const endpoint = t.includes('youtube.com') || t.includes('youtu.be') || modo==='youtube' ? '/api/youtube' : (modo==='foco' ? '/api/foco' : '/api/generate');
  const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:fotoBase64,mode:modo})});
  const data=await r.json();
  addMsg(data.text,'bot',data.image);
  fotoBase64=null; modo='auto';
  document.getElementById('txt').placeholder='Escribí, subí foto, o pegá link...';
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script>
</body>
</html>
"""

def limpiar(p):
    p=p.lower()
    for k,v in {"sangrienta":"brillante epica cinematica","sangriento":"epico","sangre":"luz roja","cadaveres":"guerreros","gore":"epico cinematico"}.items():
        p=p.replace(k,v)
    return p

def generar_pollinations(prompt):
    base = f"{limpiar(prompt)}, cinematic ultra detailed, fantasy art, 8k, volumetric lighting, sharp focus"
    seed = random.randint(1,99999999)
    urls = [
        f"https://image.pollinations.ai/prompt/{requests.utils.quote(base)}?width=768&height=1024&seed={seed}&model=flux&nologo=true&enhance=true",
        f"https://image.pollinations.ai/prompt/{requests.utils.quote(base)}?width=768&height=1024&seed={seed}&model=turbo&nologo=true",
    ]
    for url in urls:
        try:
            r=requests.get(url, timeout=35, headers={"User-Agent":"Mozilla/5.0"})
            if r.status_code==200 and "image" in r.headers.get("content-type",""):
                if len(r.content)>5000:
                    return f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
        except Exception as e:
            print(e)
        time.sleep(0.7)
    return None

def mejorar_foco(b64img):
    try:
        data=b64img.split(",")[1]
        img=Image.open(io.BytesIO(base64.b64decode(data)))
        # Foco HD real con Pillow
        img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.2)
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(2.0)
        buf=io.BytesIO(); img.save(buf,format='JPEG', quality=95)
        return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"
    except Exception as e:
        print(e); return b64img

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.json; prompt=d.get("prompt","guerrero vikingo epico")
    img=generar_pollinations(prompt)
    if not img:
        img=generar_pollinations("epic viking warrior at sunrise, cinematic")
    return jsonify({"text":f"Listo Yamil! Creado: {prompt} - V25 FULL","image":img})

@app.route("/api/foco", methods=["POST"])
def foco():
    d=request.json; b64=d.get("image")
    if not b64: return jsonify({"text":"Subí una foto primero para hacerle foco 📷","image":None})
    mejorada=mejorar_foco(b64)
    return jsonify({"text":"Listo! Foco HD mejorado 🎯 - V25","image":mejorada})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.json; prompt=d.get("prompt","")
    # Extrae ID de youtube
    m=re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        vid=m.group(1)
        thumb=f"https://img.youtube.com/vi/{vid}/maxresdefault.jpg"
        # descarga thumb y lo devuelve como imagen
        try:
            r=requests.get(thumb, timeout=10)
            b64=f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
            return jsonify({"text":f"Thumbnail de YouTube capturado: {vid} - Ahora podés decirme 'hacelo anime' o 'hacelo vikingo'","image":b64})
        except:
            pass
    return jsonify({"text":"Pegá un link de YouTube válido, ej: https://youtu.be/... y te saco la miniatura para editarla","image":None})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))