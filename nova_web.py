import os, base64, io, random, time
from flask import Flask, request, jsonify, render_template_string
import requests
from PIL import Image, ImageDraw

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V24</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed}
.btn-borrar{background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white}
.chat{padding:10px;padding-bottom:90px}
.msg{max-width:85%;padding:12px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040}
.img-msg{width:100%;border-radius:12px;margin-top:8px}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
button{border-radius:12px;padding:10px 14px;border:none;font-weight:bold}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V24</b><button class="btn-borrar" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black">📷 Foto</button>
<input id="txt" placeholder="Escribí o subí foto..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white"> > </button>
</div>
<script>
let fotoBase64 = null;
function subirFoto(input){
  const f=input.files[0]; if(!f)return;
  const r=new FileReader();
  r.onload=e=>{ fotoBase64=e.target.result; addMsg('Foto cargada 📷','user'); };
  r.readAsDataURL(f);
}
function addMsg(text,who,img=null){
  const d=document.createElement('div'); d.className='msg '+who; d.textContent=text;
  if(img){ const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d);
  window.scrollTo(0,document.body.scrollHeight);
  localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
async function enviar(){
  const t=document.getElementById('txt').value.trim();
  if(!t && !fotoBase64)return;
  addMsg(t||'Usar foto','user',fotoBase64);
  document.getElementById('txt').value='';
  const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:fotoBase64})});
  const data=await r.json();
  addMsg(data.text,'bot',data.image);
  fotoBase64=null;
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script>
</body>
</html>
"""

def limpiar(p):
    p=p.lower()
    for k,v in {"sangrienta":"brillante epica","sangriento":"epico","sangre":"luz roja","cadaveres":"guerreros","gore":"epico"}.items():
        p=p.replace(k,v)
    return p

def intentar_url(url):
    try:
        r=requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and r.headers.get("content-type","").startswith("image"):
            if len(r.content)>4000:
                return base64.b64encode(r.content).decode()
    except Exception as e:
        print("fail url", e)
    return None

def generar(prompt):
    prompt_limpio = limpiar(prompt)
    base = f"{prompt_limpio}, cinematic, ultra detailed, fantasy art, 8k, dramatic lighting"
    seed = random.randint(1,9999999)
    # 3 servidores diferentes
    urls = [
        f"https://image.pollinations.ai/prompt/{requests.utils.quote(base)}?width=512&height=768&seed={seed}&model=flux&nologo=true",
        f"https://image.pollinations.ai/prompt/{requests.utils.quote(base)}?width=512&height=768&seed={seed}&nologo=true",
        f"https://pollinations.ai/p/{requests.utils.quote(base)}?width=512&height=768&seed={seed}"
    ]
    for url in urls:
        b64 = intentar_url(url)
        if b64:
            return f"data:image/jpeg;base64,{b64}"
        time.sleep(0.5)
    return None

def fallback(prompt):
    img=Image.new('RGB',(512,768),color=(20,10,50))
    d=ImageDraw.Draw(img)
    d.text((20,300), prompt[:150], fill=(255,255,255))
    buf=io.BytesIO(); img.save(buf,format='JPEG')
    return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    data=request.json
    prompt=data.get("prompt","guerrero vikingo epico")
    if not prompt: prompt="guerrero vikingo epico"
    img=generar(prompt)
    if not img:
        img=fallback(prompt)
        txt=f"Te hice el vikingo (servidor lento, reintentá): {prompt}"
    else:
        txt=f"Listo Yamil! Te hice: {prompt} - V24"
    return jsonify({"text":txt,"image":img})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))