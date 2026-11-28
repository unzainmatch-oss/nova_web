import os
import re
import json
import base64
import threading
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

MEMORIA_FILE = "nova_memoria.json"
MEMORIA_LOCK = threading.Lock()

HEADERS_WEB = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "es-AR,es;q=0.9,en;q=0.8"
}

ESTILOS_PROMPTS = {
    "": "",
    "neon": "glowing neon light outlines and vibrant cyan/magenta neon rim lighting around the subject on a dark moody scene",
    "anime": "high quality Japanese anime illustration style, expressive linework, vivid colors, cinematic lighting",
    "lapiz": "detailed hand-drawn graphite pencil sketch on textured paper, fine shading and clean line art",
    "cyberpunk": "futuristic cyberpunk aesthetic, neon city glow, high-tech atmosphere, dramatic contrast"
}

def cargar_memoria():
    with MEMORIA_LOCK:
        if not os.path.exists(MEMORIA_FILE):
            return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}
        try:
            with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                return {
                    "perfil": d.get("perfil", {"creador": "Yamil"}),
                    "notas": d.get("notas", []),
                    "historial": d.get("historial", [])
                }
        except Exception:
            return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}

def guardar_memoria(data):
    with MEMORIA_LOCK:
        tmp = f"{MEMORIA_FILE}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, MEMORIA_FILE)

HTML_PAGE = """
<!DOCTYPE html><html lang="es"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Nova Neon</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
*{box-sizing:border-box}html,body{height:100%;margin:0}
body{background:#050510;color:#e8e8ff;font-family:system-ui;display:flex;flex-direction:column;overflow:hidden}
.header{padding:14px 16px;background:#0d0d1a;border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;align-items:center;z-index:10}
.header b{font-family:'Orbitron';letter-spacing:4px;color:#fff;text-shadow:0 0 10px #8b5cf6,0 0 20px #00ffff}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:92%;padding:12px 15px;border-radius:16px;font-size:15px;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6)}
.nova{align-self:flex-start;background:rgba(23,23,42,0.92);border:1px solid #8b5cf6}
.attachBar{display:none;align-items:center;gap:8px;padding:8px 12px;background:#121226;border-top:1px solid #8b5cf6;flex-wrap:wrap}
.attachBar.active{display:flex}
.attachBar img{width:46px;height:46px;object-fit:cover;border-radius:8px;border:1px solid #00ffff}
select{padding:8px 10px;border-radius:10px;border:1px solid #00ffff;background:#1c1c30;color:#fff;font-size:12px;outline:none}
.inputBar{position:sticky;bottom:0;display:flex;gap:6px;padding:10px;background:#0d0d1a;border-top:2px solid #00ffff;z-index:20;flex-wrap:wrap}
input{flex:1;min-width:130px;padding:12px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none;font-size:15px}
button{padding:11px 13px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer;font-size:13px}
button.listening{background:linear-gradient(135deg,#dc2626,#991b1b);border-color:#ff6b6b;box-shadow:0 0 14px #ef4444}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff;position:relative}
.yt iframe,.yt .yt-frame-slot{width:100%;height:260px;border:none;display:block}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111;flex-wrap:wrap}
.cine{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe,.cine .yt-frame-slot{height:100%!important;flex:1}
.cine .ctrl{display:none}
.cinema-bulb{display:none;position:fixed;top:20px;right:20px;z-index:10002;width:56px;height:56px;border-radius:50%;background:rgba(15,23,42,0.9);color:#64748b;align-items:center;justify-content:center;cursor:pointer;border:2px solid #475569}
.cine .cinema-bulb{display:flex!important}
.cinema-bulb.bulb-on{background:radial-gradient(circle,#fef08a 0%,#f59e0b 85%);color:#78350f;box-shadow:0 0 30px #facc15;border-color:#fef9c3}
.cinema-bulb svg{width:28px;height:28px;fill:currentColor}
.safe{font-size:11px;color:#00ff88;border:1px solid #00ff88;padding:3px 8px;border-radius:20px;display:inline-block;margin-bottom:6px}
.gen-img{max-width:100%;border-radius:12px;border:2px solid #00ffff;margin-top:8px;display:block}
.prev-img{max-width:200px;border-radius:10px;border:1px solid #00ffff;margin-top:6px;display:block}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON</b><button onclick="borrar()" style="font-size:11px">Borrar</button></div>
<div id="chat"></div>

<div class="attachBar" id="attachBar">
  <img id="attachThumb" src="" alt="preview">
  <span id="attachName" style="font-size:12px;color:#00ffff;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">Foto lista</span>
  <select id="estiloSelect" title="Estilo rápido">
    <option value="">Estilo: Normal</option>
    <option value="neon">Neón</option>
    <option value="anime">Anime</option>
    <option value="lapiz">Lápiz</option>
    <option value="cyberpunk">Cyberpunk</option>
  </select>
  <button onclick="limpiarAdjunto()" style="padding:6px 10px;font-size:11px">Quitar</button>
</div>

<div class="inputBar">
  <input type="file" id="fileInput" accept="image/*" style="display:none">
  <button id="btnFoto" title="Subir foto">📷</button>
  <input id="inp" placeholder="Hablá, pedí un video o editá una foto...">
  <button id="mic" title="Hablar">MIC</button>
  <button id="send">></button>
</div>

<script src="https://www.youtube.com/iframe_api"></script>
<script>
let hist = JSON.parse(localStorage.getItem('nova_hist') || '[]');
let ytReady = false;
const ytPlayers = {};
const chat = document.getElementById('chat');
let fotoAdjuntaDataUrl = null;

function onYouTubeIframeAPIReady(){
  ytReady = true;
  document.querySelectorAll('.yt[data-vid]').forEach(b => initPlayerForBox(b));
}

function escapeHtml(s){
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function renderMsg(t, q, html=false, save=true){
  const d = document.createElement('div');
  d.className = 'msg ' + q;
  if(html) d.innerHTML = t;
  else d.textContent = t;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  if(save){
    hist.push({t, q, html});
    try { localStorage.setItem('nova_hist', JSON.stringify(hist.slice(-30))); } catch(e) {}
  }
  if(html){
    d.querySelectorAll('.yt[data-vid]').forEach(b => initPlayerForBox(b));
  }
  return d;
}

function initPlayerForBox(box){
  if(!ytReady || box.dataset.initialized === '1') return;
  const vid = box.dataset.vid;
  const slot = box.querySelector('.yt-frame-slot');
  if(!vid || !slot) return;
  box.dataset.initialized = '1';
  const pid = 'player-' + box.id;
  slot.id = pid;
  ytPlayers[box.id] = new YT.Player(pid, {
    videoId: vid,
    host: 'https://www.youtube-nocookie.com',
    playerVars: {autoplay:1, rel:0, modestbranding:1, playsinline:1},
    events: {
      onStateChange: (e) => {
        const bulb = box.querySelector('.cinema-bulb');
        if(e.data === 1){
          box.classList.add('is-playing');
          if(box.classList.contains('cine') && bulb) bulb.classList.add('bulb-on');
        } else {
          box.classList.remove('is-playing');
          if(bulb) bulb.classList.remove('bulb-on');
        }
      }
    }
  });
}

function enterCine(bid){ document.getElementById(bid)?.classList.add('cine'); }
function prenderFocoYSalirCine(bid){
  const b = document.getElementById(bid);
  if(!b) return;
  const bulb = b.querySelector('.cinema-bulb');
  if(bulb) bulb.classList.add('bulb-on');
  setTimeout(() => {
    b.classList.remove('cine');
    if(bulb) bulb.classList.remove('bulb-on');
  }, 350);
}

function playSafe(id, title, source){
  const bid = 'yt-' + id + '-' + Date.now();
  const svg = '<svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>';
  const wa = `https://wa.me/?text=${encodeURIComponent(title + ' https://youtu.be/' + id)}`;
  const html = `<div><span class="safe">${escapeHtml(source)}</span><br>${escapeHtml(title)}</div>
    <div class="yt" id="${bid}" data-vid="${escapeHtml(id)}">
      <button class="cinema-bulb" onclick="prenderFocoYSalirCine('${bid}')">${svg}</button>
      <div class="yt-frame-slot"></div>
      <div class="ctrl">
        <button onclick="enterCine('${bid}')">🎬 Cine</button>
        <button onclick="document.getElementById('${bid}').querySelector('iframe')?.requestFullscreen()">Full</button>
        <button onclick="window.open('${wa}','_blank')" style="background:#25D366;border-color:#25D366">WhatsApp</button>
        <button onclick="document.getElementById('${bid}').remove()">X</button>
      </div>
    </div>`;
  renderMsg(html, 'nova', true, true);
}

function renderImagenGenerada(imgUrl, caption, badge='NOVA STUDIO'){
  const html = `<div><span class="safe">${escapeHtml(badge)}</span><br>${escapeHtml(caption)}</div>
    <img class="gen-img" src="${escapeHtml(imgUrl)}" alt="Imagen generada por Nova" loading="lazy">
    <div style="margin-top:8px"><a href="${escapeHtml(imgUrl)}" download="nova_neon.jpg" target="_blank" style="color:#00ffff;font-size:13px">⬇ Abrir / Descargar imagen</a></div>`;
  renderMsg(html, 'nova', true, true);
}

/* --- SUBIR Y COMPRIMIR FOTO EN CANVAS --- */
const fileInput = document.getElementById('fileInput');
const btnFoto = document.getElementById('btnFoto');
const attachBar = document.getElementById('attachBar');
const attachThumb = document.getElementById('attachThumb');
const attachName = document.getElementById('attachName');
const estiloSelect = document.getElementById('estiloSelect');

btnFoto.addEventListener('click', () => fileInput.click());

function comprimirImagenFile(file, maxSide = 1024, quality = 0.8){
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = reject;
    reader.onload = () => {
      const img = new Image();
      img.onerror = reject;
      img.onload = () => {
        let w = img.width;
        let h = img.height;
        if(w > maxSide || h > maxSide){
          if(w >= h){
            h = Math.round((h * maxSide) / w);
            w = maxSide;
          } else {
            w = Math.round((w * maxSide) / h);
            h = maxSide;
          }
        }
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, w, h);
        resolve(canvas.toDataURL('image/jpeg', quality));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

fileInput.addEventListener('change', async () => {
  const file = fileInput.files[0];
  if(!file) return;
  attachName.textContent = 'Optimizando foto...';
  attachBar.classList.add('active');
  try {
    fotoAdjuntaDataUrl = await comprimirImagenFile(file, 1024, 0.8);
    attachThumb.src = fotoAdjuntaDataUrl;
    attachName.textContent = file.name;
  } catch(e) {
    limpiarAdjunto();
    renderMsg('No pude leer esa imagen. Probá con otra foto.', 'nova');
  }
});

function limpiarAdjunto(){
  fotoAdjuntaDataUrl = null;
  fileInput.value = '';
  estiloSelect.value = '';
  attachBar.classList.remove('active');
}

/* --- MICROFONO (VOZ A TEXTO) --- */
const micBtn = document.getElementById('mic');
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let isListening = false;

if(SpeechRecognition){
  recognition = new SpeechRecognition();
  recognition.lang = 'es-AR';
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  recognition.onstart = () => {
    isListening = true;
    micBtn.classList.add('listening');
    micBtn.textContent = 'ON';
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    const inp = document.getElementById('inp');
    inp.value = transcript;
    enviar();
  };

  recognition.onerror = () => {
    renderMsg('No pude escuchar bien el micrófono. Probá de nuevo o escribí.', 'nova');
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove('listening');
    micBtn.textContent = 'MIC';
  };

  micBtn.addEventListener('click', () => {
    if(isListening) recognition.stop();
    else recognition.start();
  });
} else {
  micBtn.addEventListener('click', () => {
    renderMsg('Tu navegador no soporta reconocimiento de voz. Usá Chrome o Edge.', 'nova');
  });
}

/* --- ENVIAR MENSAJE --- */
async function enviar(){
  const inp = document.getElementById('inp');
  const txt = inp.value.trim();
  const imgActual = fotoAdjuntaDataUrl;
  const estiloActual = estiloSelect.value;

  if(!txt && !imgActual) return;

  const etiquetaEstilo = estiloActual ? ` [Estilo: ${estiloSelect.options[estiloSelect.selectedIndex].text}]` : '';
  if(imgActual){
    const userHtml = `${txt ? escapeHtml(txt) : 'Editar foto'}${escapeHtml(etiquetaEstilo)}<br><img class="prev-img" src="${imgActual}" alt="Foto enviada">`;
    renderMsg(userHtml, 'user', true, true);
  } else {
    renderMsg(txt, 'user');
  }

  inp.value = '';
  limpiarAdjunto();

  const loadMsg = imgActual ? '⚡ Nova analizando y editando tu foto...' : '⚡ Nova procesando...';
  const load = renderMsg(loadMsg, 'nova', false, false);

  try{
    const payload = {
      message: txt || 'Editá esta foto manteniendo el sujeto principal',
      image: imgActual || null,
      style: estiloActual || ''
    };
    const r = await fetch('/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const data = await r.json();
    load.remove();

    if(data.imageUrl){
      renderImagenGenerada(data.imageUrl, data.reply || 'Imagen lista', data.source || 'NOVA STUDIO');
    } else if(data.ytId){
      playSafe(data.ytId, data.reply, data.source);
    } else {
      renderMsg(data.reply || 'Sin respuesta', 'nova');
    }
  } catch(e){
    load.remove();
    renderMsg('Error de red o tiempo agotado.', 'nova');
  }
}

document.getElementById('send').addEventListener('click', enviar);
document.getElementById('inp').addEventListener('keydown', e => {
  if(e.key === 'Enter'){ e.preventDefault(); enviar(); }
});

async function borrar(){
  if(confirm('¿Borrar historial y memoria?')){
    localStorage.removeItem('nova_hist');
    hist = [];
    chat.innerHTML = '';
    await fetch('/memoria/reset', {method: 'POST'});
    renderMsg('⚡ Reiniciada', 'nova');
  }
}

function init(){
  if(hist.length === 0){
    renderMsg('⚡ V21.0 NEON ESTILOS - Selector rápido, Voz MIC y YouTube directo', 'nova', false, true);
  } else {
    hist.forEach(x => renderMsg(x.t, x.q, x.html, false));
  }
}

init();
</script>
</body>
</html>
"""

FALLBACK_VIDEOS = {
    "superman 2025": ("x6DJNF3j19E", "Superman (2025) | Trailer Oficial DC", "NEON OFICIAL"),
    "superman": ("x6DJNF3j19E", "Superman 2025 Trailer Oficial", "NEON OFICIAL"),
    "god of war 2018": ("rhrd3F77ox0", "God of War 2018 - Vegetta777 Completo", "NEON 8 HORAS"),
    "god of war": ("rhrd3F77ox0", "God of War Historia Completa", "NEON LARGO"),
    "bts swim": ("Ukh1P4GKPYU", "BTS - SWIM Official (ARIRANG)", "NEON MUSIC"),
    "bts": ("Ukh1P4GKPYU", "BTS - SWIM", "NEON MUSIC"),
}

PIPED_SERVERS = [
    "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
    "https://pipedapi.adminforge.de/search?q={}&filter=videos",
    "https://api.piped.private.coffee/search?q={}&filter=videos",
]

INVIDIOUS_SERVERS = [
    "https://yewtu.be/api/v1/search?q={}&type=video",
    "https://inv.nadeko.net/api/v1/search?q={}&type=video",
]

def limpiar(query: str) -> str:
    q = query.lower()
    q = re.sub(r"\b(la pelicula de|pelicula de|peli de|la nueva|pelicula|película|video de|quiero que busques en|busques en|youtube|poneme|poné|pone|buscar|busca)\b", " ", q)
    q = re.sub(r"\s+", " ", q).strip()
    if "superman" in q: return "Superman 2025 trailer oficial"
    if "god of war" in q and "2018" in q: return "God of War 2018 Vegetta777"
    if "bts" in q and "swim" in q: return "BTS SWIM ARIRANG official"
    return q or query.strip()

def extract_id(u):
    if not u: return ""
    if "v=" in u: return u.split("v=")[-1].split("&")[0]
    return u.rstrip("/").split("/")[-1]

def buscar_youtube_directo(q_enc: str):
    try:
        url = f"https://www.youtube.com/results?search_query={q_enc}"
        r = requests.get(url, headers=HEADERS_WEB, timeout=6)
        if r.status_code == 200:
            match = re.search(r'var ytInitialData = ({.*?});</script>', r.text)
            if match:
                data = json.loads(match.group(1))
                sections = data["contents"]["twoColumnSearchResultsRenderer"]["primaryContents"]["sectionListRenderer"]["contents"]
                for sec in sections:
                    items = sec.get("itemSectionRenderer", {}).get("contents", [])
                    for it in items:
                        vr = it.get("videoRenderer")
                        if vr and vr.get("videoId"):
                            vid = vr["videoId"]
                            runs = vr.get("title", {}).get("runs", [])
                            title = runs[0]["text"] if runs else "Video de YouTube"
                            dur = vr.get("lengthText", {}).get("simpleText", "HD")
                            return vid, title, f"NEON DIRECT • {dur}"
    except Exception:
        pass
    return None, None, None

def buscar_youtube(query: str):
    q_limpia = limpiar(query)
    ql = q_limpia.lower()

    for key, val in FALLBACK_VIDEOS.items():
        if key in ql or ql in key:
            return val

    q_enc = urllib.parse.quote(q_limpia)

    vid, title, src = buscar_youtube_directo(q_enc)
    if vid:
        return vid, title, src

    for tmpl in PIPED_SERVERS:
        try:
            r = requests.get(tmpl.format(q_enc), timeout=4)
            if r.status_code != 200: continue
            items = r.json().get("items", [])[:15]
            cands = [
                (extract_id(it.get("url", "")), it.get("title", "Video"), int(it.get("duration") or 0))
                for it in items if it.get("type") == "stream" and extract_id(it.get("url", ""))
            ]
            if cands:
                cands.sort(key=lambda x: x[2], reverse=True)
                return cands[0][0], cands[0][1], f"NEON {cands[0][2]//60} min"
        except Exception:
            continue

    for tmpl in INVIDIOUS_SERVERS:
        try:
            r = requests.get(tmpl.format(q_enc), timeout=4)
            if r.status_code != 200: continue
            items = r.json()
            if not isinstance(items, list): continue
            cands = [
                (it.get("videoId"), it.get("title", "Video"), int(it.get("lengthSeconds") or 0))
                for it in items[:15] if it.get("videoId")
            ]
            if cands:
                cands.sort(key=lambda x: x[2], reverse=True)
                return cands[0][0], cands[0][1], f"NEON {cands[0][2]//60} min"
        except Exception:
            continue

    return None, None, None

def traducir_a_prompt_ingles(texto_es: str) -> str:
    try:
        r = requests.post(
            "https://text.pollinations.ai/openai",
            json={
                "model": "openai",
                "messages": [
                    {
                        "role": "system",
                        "content": "Translate the user's image generation or edit request into a concise, rich English image prompt. Only return the English prompt."
                    },
                    {"role": "user", "content": texto_es}
                ]
            },
            timeout=12
        )
        if r.status_code == 200:
            ch = r.json().get("choices") or []
            if ch:
                return ch[0]["message"]["content"].strip()
    except Exception:
        pass
    return texto_es

def describir_foto_con_ia(image_data_url: str, instruccion_usuario: str) -> tuple[str, bool]:
    prompt_vision = (
        "Look closely at this image. Describe ONLY what is actually visible: "
        "subject, pose, clothing/armor, objects, background, and colors. "
        f"Then describe how to apply this edit while keeping the exact same subject, pose, and composition: '{instruccion_usuario}'. "
        "Output ONLY a concise English image prompt."
    )

    modelos_a_probar = ["openai", "openai-large", "gemini", "claude"]
    for modelo in modelos_a_probar:
        try:
            r = requests.post(
                "https://text.pollinations.ai/openai",
                json={
                    "model": modelo,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt_vision},
                                {"type": "image_url", "image_url": {"url": image_data_url}}
                            ]
                        }
                    ]
                },
                timeout=18
            )
            if r.status_code == 200:
                ch = r.json().get("choices") or []
                txt = (ch[0]["message"]["content"] or "").strip() if ch else ""
                bajo = txt.lower()
                if (
                    len(txt) > 30
                    and "i cannot" not in bajo
                    and "as an ai" not in bajo
                    and "no image" not in bajo
                ):
                    return txt, True
        except Exception:
            continue

    instruccion_en = traducir_a_prompt_ingles(instruccion_usuario)
    fallback_prompt = (
        f"Edit based on user's reference photo: {instruccion_en}. "
        f"Single cohesive image, no watermark, high detail."
    )
    return fallback_prompt, False

def generar_imagen_url(prompt_final: str, ref_image_url: str = None) -> str:
    seed = abs(hash(prompt_final)) % 999999
    limpio = re.sub(r"\s+", " ", prompt_final)[:450]
    encoded = urllib.parse.quote(limpio)

    candidatas = []
    if ref_image_url and ref_image_url.startswith("http"):
        ref_enc = urllib.parse.quote(ref_image_url, safe="")
        candidatas.append(
            f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&nologo=true&image={ref_enc}"
        )
    candidatas.append(
        f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&nologo=true"
    )

    for url in candidatas:
        try:
            resp = requests.get(url, timeout=30)
            if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image/"):
                b64 = base64.b64encode(resp.content).decode("utf-8")
                mime = resp.headers.get("content-type", "image/jpeg").split(";")[0]
                return f"data:{mime};base64,{b64}"
        except Exception:
            continue
    return candidatas[-1]

def es_pedido_de_imagen(texto: str) -> bool:
    t = texto.lower()
    claves = [
        "crea una imagen", "creá una imagen", "crear imagen", "genera una imagen",
        "generá una imagen", "generar imagen", "dibuja", "dibujá", "dibujar",
        "haz una imagen", "haceme una imagen", "edita esta foto", "editá esta foto",
        "editar foto", "cambia la foto", "cambiá la foto", "transforma esta foto",
        "transformá esta foto", "estilo anime", "estilo cyberpunk", "dibujo a lapiz",
        "dibujo a lápiz", "ilustracion", "ilustración"
    ]
    return any(k in t for k in claves)

def ia_mejorada(prompt, mem):
    sys_p = f"Sos Nova Neon, una IA con estilo cyberpunk creada por Yamil. Perfil: {mem.get('perfil', {})}. Respondé de forma directa, útil y con personalidad."
    msgs = [{"role": "system", "content": sys_p}]
    for t in mem.get("historial", [])[-8:]:
        msgs.append({"role": t["role"], "content": t["content"]})
    msgs.append({"role": "user", "content": prompt})
    try:
        r = requests.post(
            "https://text.pollinations.ai/openai",
            json={"model": "openai", "messages": msgs},
            timeout=15
        )
        if r.status_code == 200:
            ch = r.json().get("choices") or []
            if ch:
                return ch[0]["message"]["content"]
    except Exception:
        pass
    return None

@app.route("/")
def index():
    return HTML_PAGE

@app.route("/memoria/reset", methods=["POST"])
def reset_memoria():
    guardar_memoria({"perfil": {"creador": "Yamil"}, "notas": [], "historial": []})
    return jsonify({"ok": True})

@app.route("/chat", methods=["POST"])
def chat_api():
    body = request.get_json(silent=True) or {}
    msg = (body.get("message") or "").strip()
    img_data_url = body.get("image")
    estilo_key = (body.get("style") or "").strip().lower()
    estilo_desc = ESTILOS_PROMPTS.get(estilo_key, "")
    lower = msg.lower()

    if not msg and not img_data_url:
        return jsonify({"reply": "Escribí algo o subí una foto"})

    mem = cargar_memoria()

    if "mandar un mensaje a este numero" in lower:
        return jsonify({"reply": "No puedo mandar mensajes automáticos a números. Usá el botón verde WhatsApp del video para compartir vos."})

    if img_data_url and img_data_url.startswith("data:image/"):
        instruccion_base = msg or "Editá esta foto manteniendo el sujeto principal"
        instruccion_completa = f"{instruccion_base}. {estilo_desc}".strip() if estilo_desc else instruccion_base

        descripcion_visual, vio_foto = describir_foto_con_ia(img_data_url, instruccion_completa)
        extra_estilo = f", {estilo_desc}" if estilo_desc else ""
        prompt_con_estilo = (
            f"{descripcion_visual}{extra_estilo}, single scene, no split screen, no collage"
        )
        img_out = generar_imagen_url(prompt_con_estilo)

        aviso = ""
        if not vio_foto:
            aviso = " (Nota: el analizador de fotos no pudo leer los detalles de tu imagen esta vez, así que se generó según tu texto y estilo)."

        detalle_estilo = f" [{estilo_key.upper()}]" if estilo_key else ""
        return jsonify({
            "imageUrl": img_out,
            "source": f"NOVA FOTO EDIT{detalle_estilo}",
            "reply": f"Resultado para: «{instruccion_base}»{aviso}"
        })

    if es_pedido_de_imagen(lower):
        texto_img = f"{msg}. {estilo_desc}".strip() if estilo_desc else msg
        prompt_en = traducir_a_prompt_ingles(texto_img)
        if estilo_desc:
            prompt_en = f"{prompt_en}, {estilo_desc}"
        img_out = generar_imagen_url(prompt_en)
        return jsonify({
            "imageUrl": img_out,
            "source": "NOVA STUDIO",
            "reply": f"Acá tenés la imagen generada para: «{msg}»"
        })

    triggers_video = [
        "video", "peli", "pelicula", "película", "superman", "god of war",
        "bts", "swim", "serie", "youtube", "corto", "trailer", "tráiler",
        "musica", "música", "cancion", "canción", "poneme", "poné", "gameplay"
    ]
    if any(w in lower for w in triggers_video):
        vid, title, source = buscar_youtube(msg)
        if vid:
            return jsonify({"ytId": vid, "reply": title, "source": source})
        return jsonify({"reply": f"No pude cargar «{limpiar(msg)}» en este momento. Probá con otro título o intentá de nuevo."})

    ai = ia_mejorada(msg, mem)
    if ai:
        mem["historial"].append({"role": "user", "content": msg})
        mem["historial"].append({"role": "assistant", "content": ai})
        mem["historial"] = mem["historial"][-20:]
        guardar_memoria(mem)
        return jsonify({"reply": ai})

    return jsonify({"reply": "⚡ Soy Nova Neon. Mis circuitos están recargando, probá de nuevo en un segundo."})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)