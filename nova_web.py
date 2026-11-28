import os
import io
import re
import json
import base64
import threading
import urllib.parse
import requests
from flask import Flask, request, jsonify
from PIL import Image, ImageFilter, ImageEnhance

app = Flask(__name__)

MEMORIA_FILE = "nova_memoria.json"
MEMORIA_LOCK = threading.Lock()
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()

ESTILOS_PROMPTS = {
    "": "high quality detailed scene, clean composition, single image",
    "neon": "add glowing cyan and magenta neon light outlines around the main subjects, dark moody background, keep original subjects and poses",
    "epico": "epic dark fantasy cinematic scene, dramatic sunset lighting, glowing crimson and gold rim light, detailed armor and sword",
    "anime": "high quality Japanese anime illustration style, expressive linework, vivid colors, keep original subjects and poses",
    "lapiz": "detailed hand-drawn graphite pencil sketch on textured paper, fine shading, keep original subjects and poses",
    "cyberpunk": "futuristic cyberpunk aesthetic with glowing neon rim lights and dramatic contrast, keep original subjects and poses"
}

FALLBACK_VIDEOS = {
    "superman 2025": ("x6DJNF3j19E", "Superman (2025) | Trailer Oficial DC", "NEON OFICIAL"),
    "superman": ("x6DJNF3j19E", "Superman 2025 Trailer Oficial", "NEON OFICIAL"),
    "god of war": ("rhrd3F77ox0", "God of War 2018 Completo", "NEON 8 HORAS"),
    "bts swim": ("Ukh1P4GKPYU", "BTS - SWIM Official", "NEON MUSIC"),
}

def cargar_memoria():
    with MEMORIA_LOCK:
        if not os.path.exists(MEMORIA_FILE):
            return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}
        try:
            with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                return {"perfil": d.get("perfil", {"creador": "Yamil"}), "notas": d.get("notas", []), "historial": d.get("historial", [])}
        except: return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}

def guardar_memoria(data):
    with MEMORIA_LOCK:
        tmp = f"{MEMORIA_FILE}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, MEMORIA_FILE)

HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Nova Neon V21</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
*{box-sizing:border-box}
html{height:100%}
body{
  background:#050510;color:#e8e8ff;font-family:system-ui;margin:0;
  display:flex;flex-direction:column;
  height:100dvh;min-height:100dvh;
  overflow:hidden;
  position:fixed;inset:0;width:100%;
}
body::before{content:'';position:fixed;inset:0;background:radial-gradient(circle at 20% 30%, rgba(109,40,217,0.16), transparent 42%),radial-gradient(circle at 80% 70%, rgba(0,255,255,0.12), transparent 42%);pointer-events:none;z-index:0}
.header{padding:14px 16px;padding-top:calc(14px + env(safe-area-inset-top));background:rgba(13,13,26,0.98);border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;align-items:center;z-index:5;flex-shrink:0}
.header b{font-family:'Orbitron';letter-spacing:3px;color:#fff;text-shadow:0 0 10px #8b5cf6,0 0 20px #00ffff}
#chat{flex:1;overflow-y:auto;padding:14px;padding-bottom:110px;display:flex;flex-direction:column;gap:12px;z-index:1;min-height:0}
.msg{max-width:92%;padding:12px 15px;border-radius:16px;font-size:15px;line-height:1.48;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6);color:#fff;border:1px solid #a78bfa}
.nova{align-self:flex-start;background:rgba(23,23,42,0.92);border:1px solid #8b5cf6}
.attachBar{display:none;align-items:center;gap:8px;padding:8px 12px;background:rgba(18,18,38,0.98);border-top:1px solid #00ffff;flex-wrap:wrap;z-index:20;flex-shrink:0;position:fixed;left:0;right:0;bottom:66px}
.attachBar.active{display:flex}
.attachBar img{width:46px;height:46px;object-fit:cover;border-radius:8px;border:1px solid #00ffff}
select{padding:8px 10px;border-radius:10px;border:1px solid #00ffff;background:#1c1c30;color:#fff;font-size:12px;outline:none}
.inputBar{
  display:flex;gap:6px;
  padding:10px 12px;
  padding-bottom:calc(12px + env(safe-area-inset-bottom) + 6px);
  background:#0d0d1a;
  border-top:2px solid #00ffff;
  box-shadow:0 -5px 20px rgba(0,255,255,0.25);
  z-index:100;
  align-items:center;
  flex-shrink:0;
  position:fixed;left:0;right:0;bottom:0;width:100%;
}
input[type="text"],#inp{flex:1;min-width:80px;padding:14px 12px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none;font-size:16px}
#inp:focus{border-color:#00ffff}
button{padding:12px 11px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer;flex-shrink:0}
#mic{background:#1e293b;border-color:#00ffff}
#mic.listening{background:linear-gradient(135deg,#dc2626,#991b1b);border-color:#ff6b6b}
#btnFoto{background:#0f766e;border-color:#00ffff;color:#fff;font-size:13px}
#btnFoto.has-foto{background:#059669;box-shadow:0 0 12px #10b981}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff;position:relative}
.yt iframe,.yt .yt-frame-slot{width:100%;height:240px;border:none;display:block}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111;flex-wrap:wrap}
.cine{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe,.cine .yt-frame-slot{height:100%!important;flex:1}
.cine .ctrl{display:none}
.cinema-bulb{display:none;position:fixed;top:18px;right:18px;z-index:10001;width:52px;height:52px;border-radius:50%;background:rgba(15,23,42,0.85);color:#64748b;align-items:center;justify-content:center;cursor:pointer;border:2px solid #475569}
.cine .cinema-bulb{display:flex!important}
.cine.is-playing .cinema-bulb{display:none!important}
.cinema-bulb.bulb-on{background:radial-gradient(circle,#fef08a 0%,#f59e0b 85%);border-color:#fef9c3;color:#78350f;box-shadow:0 0 28px #facc15}
.cinema-bulb svg{width:26px;height:26px;fill:currentColor}
.safe{font-size:11px;color:#00ff88;border:1px solid #00ff88;padding:3px 8px;border-radius:20px;display:inline-block;margin-bottom:4px}
.webcard{background:rgba(16,16,42,0.9);border:1px solid #00ffff;border-radius:12px;padding:10px;margin-top:8px}
.webcard a{color:#00ffff}
.gen-img{width:100%;max-height:360px;object-fit:contain;background:#090916;border-radius:10px;margin-top:8px;border:1px solid #8b5cf6;display:block}
.prev-img{max-width:200px;border-radius:10px;border:1px solid #00ffff;margin-top:6px;display:block}
.thinking{display:flex;align-items:center;gap:8px;color:#00ffff}
.dot{width:7px;height:7px;background:#00ffff;border-radius:50%;animation:bounce 1.4s infinite}
@keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V21</b><button onclick="borrar()" style="font-size:11px;padding:6px 10px;">Borrar</button></div>
<div id="chat"></div>
<div class="attachBar" id="attachBar"><img id="attachThumb" src="" alt="preview"><span id="attachName" style="font-size:12px;color:#00ffff;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">Foto lista</span><select id="estiloSelect"><option value="">Estilo: Normal</option><option value="neon">Neón</option><option value="epico">Épico</option><option value="anime">Anime</option><option value="lapiz">Lápiz</option><option value="cyberpunk">Cyberpunk</option></select><button onclick="limpiarAdjunto()" style="padding:6px 10px;font-size:11px">Quitar</button></div>
<div class="inputBar"><input type="file" id="fileInput" accept="image/*" style="display:none"><button type="button" id="btnFoto">📷 Foto</button><input type="text" id="inp" placeholder="Escribí o subí foto..." autocomplete="off"><button type="button" id="mic">MIC</button><button type="button" id="send">></button></div>
<script src="https://www.youtube.com/iframe_api"></script>
<script>
let hist=JSON.parse(localStorage.getItem('nova_hist')||'[]');
let ytReady=false; const chat=document.getElementById('chat');
let fotoAdjuntaDataUrl=null;
function onYouTubeIframeAPIReady(){ytReady=true;document.querySelectorAll('.yt[data-vid]').forEach(b=>initPlayerForBox(b));}
function escapeHtml(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function renderMsg(t,q,html=false,save=true){
  const d=document.createElement('div');d.className='msg '+q;
  if(html)d.innerHTML=t;else d.textContent=t;
  chat.appendChild(d);chat.scrollTop=chat.scrollHeight;
  if(save){hist.push({t,q,html});try{localStorage.setItem('nova_hist',JSON.stringify(hist.slice(-25)));}catch(e){}}
  if(html){d.querySelectorAll('.yt[data-vid]').forEach(b=>initPlayerForBox(b));}
  return d;
}
function initPlayerForBox(box){
  if(!ytReady||box.dataset.initialized==='1')return;
  const vid=box.dataset.vid;const slot=box.querySelector('.yt-frame-slot');
  if(!vid||!slot)return;box.dataset.initialized='1';
  const pid='player-'+box.id;slot.id=pid;
  new YT.Player(pid,{videoId:vid,host:'https://www.youtube-nocookie.com',playerVars:{autoplay:1,rel:0,modestbranding:1,playsinline:1},
  events:{onStateChange:(e)=>{if(e.data===1)box.classList.add('is-playing');else box.classList.remove('is-playing');}}});
}
function enterCine(bid){document.getElementById(bid)?.classList.add('cine');}
function prenderFocoYSalirCine(bid){const b=document.getElementById(bid);const bulb=b.querySelector('.cinema-bulb');if(bulb)bulb.classList.add('bulb-on');setTimeout(()=>{b.classList.remove('cine');b.classList.remove('is-playing');if(bulb)bulb.classList.remove('bulb-on');},350);}
function init(){if(hist.length===0){renderMsg('⚡ V21.7 FIX CELULAR: barra abajo ya visible. Tocá 📷 Foto.','nova',false,true);}else{hist.forEach(x=>renderMsg(x.t,x.q,x.html,false));}}
function playSafe(id,title,source,legal){
  const bid='yt-'+id+'-'+Date.now();
  const svg='<svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>';
  const wa=`https://wa.me/?text=${encodeURIComponent(title+' https://youtu.be/'+id)}`;
  const html=`<div><span class="safe">✓ ${escapeHtml(source)}</span><br>${escapeHtml(title)}</div><div class="yt" id="${bid}" data-vid="${escapeHtml(id)}"><button class="cinema-bulb" onclick="prenderFocoYSalirCine('${bid}')">${svg}</button><div class="yt-frame-slot"></div><div class="ctrl"><button onclick="enterCine('${bid}')">🎬 Cine</button><button onclick="document.getElementById('${bid}').querySelector('iframe')?.requestFullscreen()">Full</button><button onclick="window.open('${wa}','_blank')" style="background:#25D366;border-color:#25D366">WhatsApp</button><button onclick="document.getElementById('${bid}').remove()">X</button></div></div>${legal||''}`;
  renderMsg(html,'nova',true,true);
}
function showThinking(t='⚡ Nova pensando'){return renderMsg(`<div class="thinking"><span>${escapeHtml(t)}</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>`,'nova',true,false);}
const fileInput=document.getElementById('fileInput');const btnFoto=document.getElementById('btnFoto');const attachBar=document.getElementById('attachBar');const attachThumb=document.getElementById('attachThumb');const attachName=document.getElementById('attachName');const estiloSelect=document.getElementById('estiloSelect');
btnFoto.addEventListener('click',()=>{fileInput.value='';fileInput.click();});
function comprimirImagenFile(file,maxSide=768,quality=0.82){
  return new Promise((resolve,reject)=>{
    const r=new FileReader();r.onerror=reject;
    r.onload=()=>{const img=new Image();img.onerror=reject;img.onload=()=>{let w=img.width,h=img.height;if(w>maxSide||h>maxSide){if(w>=h){h=Math.round(h*maxSide/w);w=maxSide;}else{w=Math.round(w*maxSide/h);h=maxSide;}}const c=document.createElement('canvas');c.width=w;c.height=h;c.getContext('2d').drawImage(img,0,0,w,h);resolve(c.toDataURL('image/jpeg',quality));};img.src=r.result;};
    r.readAsDataURL(file);
  });
}
fileInput.addEventListener('change',async()=>{const f=fileInput.files&&fileInput.files[0];if(!f)return;attachName.textContent='Cargando...';attachBar.classList.add('active');try{fotoAdjuntaDataUrl=await comprimirImagenFile(f,768,0.82);attachThumb.src=fotoAdjuntaDataUrl;attachName.textContent=f.name||'Foto';btnFoto.classList.add('has-foto');}catch(e){limpiarAdjunto();renderMsg('No se pudo cargar foto','nova');}});
function limpiarAdjunto(){fotoAdjuntaDataUrl=null;fileInput.value='';estiloSelect.value='';attachBar.classList.remove('active');btnFoto.classList.remove('has-foto');}
async function enviar(){
  const inp=document.getElementById('inp');const txt=inp.value.trim();const imgActual=fotoAdjuntaDataUrl;const estiloActual=estiloSelect.value;
  if(!txt&&!imgActual)return;
  const et=estiloActual?` [${estiloSelect.options[estiloSelect.selectedIndex].text}]`:'';
  if(imgActual)renderMsg(`${txt?escapeHtml(txt):'Editar foto'}${escapeHtml(et)}<br><img class="prev-img" src="${imgActual}">`,'user',true,false);
  else renderMsg(txt+et,'user');
  inp.value='';limpiarAdjunto();
  const load=showThinking(imgActual?'⚡ Nova editando foto':'⚡ Nova pensando');
  try{
    const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:txt||'Edita esta foto',image:imgActual||null,style:estiloActual||''})});
    const data=await r.json();load.remove();
    if(data.ytId)playSafe(data.ytId,data.reply,data.source,data.legalHtml);
    else if(data.progHtml)renderMsg((data.reply||'')+data.progHtml,'nova',true,true);
    else renderMsg(data.reply||'Sin respuesta','nova');
  }catch(e){load.remove();renderMsg('Error de red, probá de nuevo','nova');}
}
document.getElementById('send').addEventListener('click',enviar);
document.getElementById('inp').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();enviar();}});
document.getElementById('mic').addEventListener('click',()=>{
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Rec){alert('Usá Chrome');return;}
  const rec=new Rec();rec.lang='es-AR';rec.start();
  rec.onresult=ev=>{document.getElementById('inp').value=ev.results[0][0].transcript;enviar();};
});
async function borrar(){if(confirm('¿Borrar?')){localStorage.removeItem('nova_hist');hist=[];chat.innerHTML='';await fetch('/memoria/reset',{method:'POST'});renderMsg('⚡ Reiniciada','nova');}}
init();
</script>
</body>
</html>
"""

PIPED_SERVERS = [
    "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
    "https://pipedapi.adminforge.de/search?q={}&filter=videos",
    "https://api.piped.private.coffee/search?q={}&filter=videos",
    "https://pipedapi.moomoo.me/search?q={}&filter=videos",
]
INVIDIOUS_SERVERS = [
    "https://inv.nadeko.net/api/v1/search?q={}&type=video",
    "https://yewtu.be/api/v1/search?q={}&type=video",
    "https://vid.puffyan.us/api/v1/search?q={}&type=video",
]

def detectar_modo_duracion(lower: str) -> str:
    if any(w in lower for w in ["corto", "30 min", "media hora", "capitulo"]): return "corto"
    if any(w in lower for w in ["2 horas", "larga", "completa", "pelicula", "película"]): return "largo"
    return "normal"

def cumple_duracion(dur: int, modo: str) -> bool:
    if modo == "corto": return 600 <= dur <= 2700
    if modo == "largo": return dur >= 3000
    return dur >= 180

def limpiar_consulta_video(query: str) -> str:
    limpia = re.sub(r"\b(poneme|pone|buscame|traeme|reproducir|un video de|video de|corto de|peli de|pelicula de|película de|de 30 minutos|youtube)\b", " ", query.lower())
    limpia = re.sub(r"\s+", " ", limpia).strip()
    if "superman" in limpia: return "Superman 2025 trailer oficial"
    if "god of war" in limpia and "2018" in limpia: return "God of War 2018 Vegetta777"
    if "bts" in limpia and "swim" in limpia: return "BTS SWIM ARIRANG official"
    return limpia or query.strip()

def extract_video_id(raw_url: str) -> str:
    if not raw_url: return ""
    if "v=" in raw_url: return raw_url.split("v=")[-1].split("&")[0]
    return raw_url.rstrip("/").split("/")[-1]

def buscar_youtube_inteligente(query: str, modo: str = "normal"):
    q_limpia = limpiar_consulta_video(query)
    ql = q_limpia.lower()
    for key in FALLBACK_VIDEOS:
        if key in ql or ql in key: return FALLBACK_VIDEOS[key]
    codificada = urllib.parse.quote(q_limpia)
    for template in PIPED_SERVERS:
        try:
            resp = requests.get(template.format(codificada), timeout=6)
            if resp.status_code != 200: continue
            items = resp.json().get("items", [])[:30]
            cands=[]
            for item in items:
                if item.get("type")!="stream": continue
                dur=int(item.get("duration") or 0)
                if not cumple_duracion(dur, modo): continue
                vid=extract_video_id(item.get("url",""))
                if vid: cands.append((vid,item.get("title","Video"),dur))
            if cands:
                cands.sort(key=lambda x: x[2], reverse=True)
                if modo=="corto": cands.sort(key=lambda x: abs(x[2]-1800))
                vid,title,dur=cands[0]
                return vid,title,f"NEON {max(1,dur//60)} min"
        except: continue
    for template in INVIDIOUS_SERVERS:
        try:
            resp = requests.get(template.format(codificada), timeout=6)
            if resp.status_code != 200: continue
            items = resp.json()
            if not isinstance(items, list): continue
            cands=[]
            for item in items[:30]:
                if item.get("type")!="video": continue
                dur=int(item.get("lengthSeconds") or 0)
                if not cumple_duracion(dur, modo): continue
                vid=(item.get("videoId") or "").strip()
                if vid: cands.append((vid,item.get("title","Video"),dur))
            if cands:
                cands.sort(key=lambda x: x[2], reverse=True)
                vid,title,dur=cands[0]
                return vid,title,f"NEON {max(1,dur//60)} min"
        except: continue
    if "superman" in query.lower(): return FALLBACK_VIDEOS["superman 2025"]
    return None,None,None

def limpiar_prompt_escena(texto_es: str) -> str:
    limpio = re.sub(r"^(crea|crear|genera|haz|dibuja)\s+(una?\s+)?(imagen|video|foto)\s+(de\s+)?","",texto_es.strip(),flags=re.IGNORECASE).strip() or texto_es.strip()
    limpio = re.sub(r"\b(sangre|cuerpos sin vida|cadáveres|muerto|muertos|matanza)\b","crimson glow and dark battlefield",limpio,flags=re.IGNORECASE)
    return limpio

def editar_foto_pillow(image_data_url: str, estilo_key: str = "neon") -> str:
    _, b64_data = image_data_url.split(",", 1)
    img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGB")
    if estilo_key == "lapiz":
        gris = img.convert("L").filter(ImageFilter.CONTOUR)
        out_io = io.BytesIO(); gris.convert("RGB").save(out_io, format="JPEG", quality=85)
        return "data:image/jpeg;base64," + base64.b64encode(out_io.getvalue()).decode("utf-8")
    bordes = img.filter(ImageFilter.FIND_EDGES)
    bordes = ImageEnhance.Brightness(bordes).enhance(2.2)
    bordes = ImageEnhance.Contrast(bordes).enhance(1.8)
    bordes_brillo = bordes.filter(ImageFilter.GaussianBlur(radius=3))
    r, g, b = bordes_brillo.split()
    neon_layer = Image.merge("RGB", (b.point(lambda x: min(255, int(x * 1.3))), r.point(lambda x: min(255, int(x * 0.6))), b)) if estilo_key=="cyberpunk" else Image.merge("RGB", (r.point(lambda x: min(255, int(x * 1.2))), g, b.point(lambda x: min(255, int(x * 1.4)))))
    base_ajustada = ImageEnhance.Brightness(img).enhance(0.78 if estilo_key != "anime" else 1.05)
    base_ajustada = ImageEnhance.Contrast(base_ajustada).enhance(1.25)
    resultado = Image.blend(base_ajustada, neon_layer, alpha=0.45)
    resultado = ImageEnhance.Color(resultado).enhance(1.45 if estilo_key == "anime" else 1.2)
    out_io = io.BytesIO(); resultado.save(out_io, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(out_io.getvalue()).decode("utf-8")

def editar_foto_ia(image_data_url: str, instruccion_es: str, estilo_key: str = "") -> tuple[str, str]:
    estilo_desc = ESTILOS_PROMPTS.get(estilo_key, ESTILOS_PROMPTS[""])
    prompt_edit = f"{limpiar_prompt_escena(instruccion_es)}. {estilo_desc}".strip()
    if OPENAI_API_KEY:
        try:
            _, b64_data = image_data_url.split(",", 1)
            raw_bytes = base64.b64decode(b64_data)
            resp = requests.post("https://api.openai.com/v1/images/edits",headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},files={"image": ("foto.jpg", io.BytesIO(raw_bytes), "image/jpeg")},data={"model": "gpt-image-1", "prompt": prompt_edit, "size": "1024x1024"},timeout=45)
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                if data:
                    if data[0].get("b64_json"): return f"data:image/png;base64,{data[0]['b64_json']}", "OpenAI Edit"
                    if data[0].get("url"): return data[0]["url"], "OpenAI Edit"
        except: pass
    return editar_foto_pillow(image_data_url, estilo_key or "neon"), f"Nova Local ({(estilo_key or 'neón').upper()})"

def generar_imagen_ia(prompt_img: str, estilo_key: str = "") -> tuple[str, str]:
    estilo_desc = ESTILOS_PROMPTS.get(estilo_key, ESTILOS_PROMPTS[""])
    prompt_final = f"{limpiar_prompt_escena(prompt_img)}. {estilo_desc}".strip()
    if OPENAI_API_KEY:
        try:
            resp = requests.post("https://api.openai.com/v1/images/generations",headers={"Authorization": f"Bearer {OPENAI_API_KEY}","Content-Type": "application/json"},json={"model": "gpt-image-1","prompt": prompt_final,"size": "1024x1024"},timeout=45)
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                if data:
                    if data[0].get("url"): return data[0]["url"], "OpenAI Studio"
                    if data[0].get("b64_json"): return f"data:image/png;base64,{data[0]['b64_json']}", "OpenAI Studio"
        except: pass
    encoded = urllib.parse.quote(prompt_final)
    return f"https://image.pollinations.ai/prompt/{encoded}?nologo=true", "Pollinations"

def ia_mejorada(prompt: str, mem: dict):
    perfil = mem.get("perfil", {}); notas = mem.get("notas", []); nombre = perfil.get("nombre") or "Yamil"
    system_prompt = f"Sos Nova Neon creada por Yamil. Hablás rioplatense natural. Conversás con {nombre}. Perfil:{perfil} Notas:{notas} Si te piden codigo das html css y python simple."
    mensajes = [{"role": "system", "content": system_prompt}]
    for turno in mem.get("historial", [])[-10:]: mensajes.append({"role": turno["role"], "content": turno["content"]})
    mensajes.append({"role": "user", "content": prompt})
    if OPENAI_API_KEY:
        try:
            resp = requests.post("https://api.openai.com/v1/chat/completions",headers={"Authorization": f"Bearer {OPENAI_API_KEY}","Content-Type": "application/json"},json={"model": "gpt-4o-mini","messages": mensajes,"temperature": 0.75},timeout=18)
            if resp.status_code == 200:
                choices = resp.json().get("choices") or []
                if choices:
                    texto = (choices[0].get("message", {}).get("content") or "").strip()
                    if texto: return texto
        except: pass
    for modelo in ("openai","mistral"):
        try:
            resp = requests.post("https://text.pollinations.ai/openai",json={"model": modelo,"messages": mensajes,"temperature": 0.75},timeout=12)
            if resp.status_code == 200:
                choices = resp.json().get("choices") or []
                if choices:
                    texto = (choices[0].get("message", {}).get("content") or "").strip()
                    if texto: return texto
        except: continue
    return f"Todo bien {nombre}, el servidor externo está lento ahora, pero decime qué querés armar y te lo hago acá mismo."

def es_pedido_de_creacion(texto: str) -> bool:
    if re.match(r"^\s*(crea|creá|crear|genera|generá|generar|haz|haceme|dibuja|dibujá)\b", texto.lower()): return True
    claves = ["generar imagen","genera una imagen","crea una imagen","dibuja ","dibujá ","dibujar "]
    return any(k in texto.lower() for k in claves)

@app.route("/")
def index(): return HTML_PAGE

@app.route("/memoria/reset", methods=["POST"])
def reset_memoria():
    guardar_memoria({"perfil": {"creador": "Yamil"}, "notas": [], "historial": []})
    return jsonify({"ok": True})

@app.route("/chat", methods=["POST"])
def chat_api():
    try:
        body = request.get_json(silent=True) or {}
        msg = (body.get("message") or "").strip()
        img_data_url = body.get("image")
        estilo_key = (body.get("style") or "").strip().lower()
        lower = msg.lower()
        if not msg and not img_data_url: return jsonify({"reply": "Decime algo y arranquemos."})
        mem = cargar_memoria()
        if lower.startswith("me llamo "):
            nombre = msg[9:].strip()
            mem["perfil"]["nombre"] = nombre
            guardar_memoria(mem)
            return jsonify({"reply": f"¡Anotado! De ahora en más te digo {nombre}."})
        for prefijo in ["recorda que ","recordá que ","acordate que ","guarda que ","guardá que "]:
            if lower.startswith(prefijo):
                nota = msg[len(prefijo):].strip()
                if nota and nota not in mem["notas"]:
                    mem["notas"].append(nota)
                    mem["notas"]=mem["notas"][-30:]
                    guardar_memoria(mem)
                return jsonify({"reply": f"Listo, guardé: «{nota}»."})
        if img_data_url and isinstance(img_data_url, str) and img_data_url.startswith("data:image/"):
            img_url, motor = editar_foto_ia(img_data_url, msg or "Edita esta foto", estilo_key)
            url_segura = img_url.replace('"', "&quot;")
            motor_seguro = motor.replace("<","&lt;").replace(">","&gt;")
            html_img = f'<div class="webcard">🎨 <b>Foto editada ({motor_seguro})</b><br><img src="{url_segura}" alt="Foto editada" class="gen-img"></div>'
            return jsonify({"reply": "Acá tenés tu foto editada:", "progHtml": html_img})
        if es_pedido_de_creacion(lower):
            img_url, motor = generar_imagen_ia(msg, estilo_key)
            if img_url:
                url_segura = img_url.replace('"', "&quot;")
                motor_seguro = motor.replace("<","&lt;").replace(">","&gt;")
                html_img = f'<div class="webcard">🖼️ <b>Imagen generada ({motor_seguro})</b><br><img src="{url_segura}" alt="Imagen generada" class="gen-img"></div>'
                return jsonify({"reply": f"Acá tenés la imagen:", "progHtml": html_img})
            return jsonify({"reply": "No pude generar la imagen ahora."})
        if any(w in lower for w in ["video","peli","pelicula","película","poner ","poneme","reproducir","youtube","superman","god of war","bts","serie","corto"]):
            modo = detectar_modo_duracion(lower)
            vid, title, source = buscar_youtube_inteligente(msg, modo=modo)
            consulta_limpia = limpiar_consulta_video(msg)
            q_enc = urllib.parse.quote(consulta_limpia)
            msg_seguro = consulta_limpia.replace("<","&lt;").replace(">","&gt;")
            legal_html = f'<div class="webcard">🎬 <b>{msg_seguro}</b><br><a href="https://www.justwatch.com/ar/buscar?q={q_enc}" target="_blank">JustWatch AR</a></div>'
            if vid: return jsonify({"ytId": vid, "reply": title, "source": source, "legalHtml": legal_html})
            return jsonify({"reply": f"No encontré video para «{msg_seguro}» ahora, probá de nuevo:", "progHtml": legal_html})
        ai_reply = ia_mejorada(msg, mem)
        mem["historial"].append({"role": "user", "content": msg})
        mem["historial"].append({"role": "assistant", "content": ai_reply})
        mem["historial"] = mem["historial"][-24:]
        guardar_memoria(mem)
        return jsonify({"reply": ai_reply})
    except Exception as e:
        print("Error chat_api:", e)
        return jsonify({"reply": "⚡ Tuve un micro corte, probá de nuevo. Estoy lista."})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)