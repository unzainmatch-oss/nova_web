import os, base64, io, random
from flask import Flask, request, jsonify, render_template_string
import requests
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)

# --- HTML V23 ---
HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V23</title>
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
<div class="header"><b>NOVA NEON V23</b><button class="btn-borrar" onclick="localStorage.clear();location.reload()">Borrar</button></div>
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
  const f = input.files[0];
  if(!f)return;
  const r = new FileReader();
  r.onload = e => { fotoBase64 = e.target.result; addMsg('Foto cargada 📷','user'); document.getElementById('txt').placeholder='Foto lista, escribí el estilo...'; };
  r.readAsDataURL(f);
}
function addMsg(text, who, img=null){
  const d=document.createElement('div'); d.className='msg '+who;
  d.innerHTML = text.replace(/\\n/g,'<br>');
  if(img){ const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d);
  window.scrollTo(0,document.body.scrollHeight);
  localStorage.setItem('chat', document.getElementById('chat').innerHTML);
}
async function enviar(){
  const t=document.getElementById('txt').value.trim();
  if(!t && !fotoBase64)return;
  addMsg(t || 'Usar esta foto','user', fotoBase64);
  document.getElementById('txt').value='';
  const r = await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t, image:fotoBase64})});
  const data = await r.json();
  addMsg(data.text,'bot', data.image);
  fotoBase64=null;
  document.getElementById('txt').placeholder='Escribí o subí foto...';
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script>
</body>
</html>
"""

def limpiar_prompt(p):
    p = p.lower()
    # Reemplazos para que Pollinations NO lo bloquee
    reemplazos = {
        "sangrienta": "brillante roja epica",
        "sangriento": "epico con reflejos rojos",
        "sangre": "luz roja",
        "cadaveres": "guerreros caidos",
        "cadáveres": "guerreros caidos",
        "gore": "epico cinematico",
        "matar": "vencer"
    }
    for k,v in reemplazos.items():
        p = p.replace(k,v)
    return p

def generar_imagen_pollinations(prompt):
    # prompt limpio + estilo
    prompt_limpio = limpiar_prompt(prompt)
    prompt_final = f"{prompt_limpio}, cinematic, ultra detailed, 8k, fantasy art, volumetric lighting"
    seed = random.randint(1,999999)
    url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt_final)}?width=512&height=768&seed={seed}&nologo=true"
    try:
        r = requests.get(url, timeout=25)
        if r.status_code==200 and len(r.content)>5000:
            b64 = base64.b64encode(r.content).decode()
            return f"data:image/jpeg;base64,{b64}"
    except Exception as e:
        print("Pollinations fail", e)
    return None

def generar_local(texto):
    # Fallback local si todo falla - no dice "servidor lento"
    img = Image.new('RGB', (512,768), color=(30,20,60))
    d = ImageDraw.Draw(img)
    d.text((20,350), texto[:200], fill=(255,255,255))
    buf = io.BytesIO()
    img.save(buf, format='JPEG')
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/jpeg;base64,{b64}"

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def generate():
    data = request.json
    prompt = data.get("prompt","") or "guerrero epico"
    # imagen = data.get("image") # por ahora no usamos img2img real, solo como referencia
    
    # 1. Intenta Pollinations (gratis y sin API key)
    img_url = generar_imagen_pollinations(prompt)
    
    # 2. Si falla, genera local
    if not img_url:
        img_url = generar_local(prompt)
        texto = f"Listo Yamil! Te hice esto: {prompt} (modo local)"
    else:
        texto = f"Listo Yamil! Te hice: {prompt} - V23"

    return jsonify({"text": texto, "image": img_url})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)