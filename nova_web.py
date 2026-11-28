import os
import re
import json
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
MEMORIA_FILE = "nova_memoria.json"
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()


def cargar_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            return {
                "perfil": d.get("perfil", {"creador": "Yamil"}),
                "notas": d.get("notas", []),
                "historial": d.get("historial", []),
            }
    except Exception:
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}


def guardar_memoria(data):
    tmp = MEMORIA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MEMORIA_FILE)


HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nova Neon V19</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
    * { box-sizing: border-box; }
    body {
      background: #050510;
      color: #e8e8ff;
      font-family: system-ui, -apple-system, sans-serif;
      margin: 0;
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }
    body::before {
      content: '';
      position: fixed;
      inset: 0;
      background:
        radial-gradient(circle at 20% 30%, rgba(109, 40, 217, 0.16), transparent 42%),
        radial-gradient(circle at 80% 70%, rgba(0, 255, 255, 0.12), transparent 42%);
      pointer-events: none;
      z-index: 0;
    }
    .header {
      padding: 14px 16px;
      background: rgba(13, 13, 26, 0.95);
      border-bottom: 2px solid #8b5cf6;
      display: flex;
      justify-content: space-between;
      align-items: center;
      box-shadow: 0 0 20px rgba(139, 92, 246, 0.6);
      z-index: 1;
    }
    .header b {
      font-family: 'Orbitron', sans-serif;
      letter-spacing: 3px;
      color: #fff;
      text-shadow: 0 0 10px #8b5cf6, 0 0 20px #00ffff;
    }
    #chat {
      flex: 1;
      overflow-y: auto;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      z-index: 1;
    }
    .msg {
      max-width: 92%;
      padding: 12px 15px;
      border-radius: 16px;
      font-size: 15px;
      line-height: 1.48;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .user {
      align-self: flex-end;
      background: linear-gradient(135deg, #6d28d9, #8b5cf6);
      color: #fff;
      box-shadow: 0 0 15px rgba(109, 40, 217, 0.7);
      border: 1px solid #a78bfa;
    }
    .nova {
      align-self: flex-start;
      background: rgba(23, 23, 42, 0.92);
      border: 1px solid #8b5cf6;
      box-shadow: 0 0 10px rgba(139, 92, 246, 0.45);
    }
    .inputBar {
      display: flex;
      gap: 8px;
      padding: 12px;
      background: rgba(13, 13, 26, 0.95);
      border-top: 2px solid #00ffff;
      box-shadow: 0 -5px 20px rgba(0, 255, 255, 0.25);
      z-index: 1;
    }
    input {
      flex: 1;
      padding: 13px 14px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: #1c1c30;
      color: #fff;
      outline: none;
      font-size: 15px;
    }
    input:focus { border-color: #00ffff; }
    button {
      padding: 12px 16px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: linear-gradient(135deg, #6d28d9, #4c1d95);
      color: #fff;
      font-weight: bold;
      cursor: pointer;
    }
    #mic { background: #1e293b; border-color: #00ffff; }
    .yt {
      background: #000;
      border-radius: 12px;
      overflow: hidden;
      margin-top: 8px;
      border: 2px solid #00ffff;
      position: relative;
    }
    .yt iframe, .yt .yt-frame-slot { width: 100%; height: 240px; border: none; display: block; }
    .yt .ctrl { display: flex; gap: 6px; padding: 8px; background: #111; }
    .cine {
      position: fixed !important;
      inset: 0 !important;
      width: 100vw !important;
      height: 100vh !important;
      z-index: 9999;
      background: #000 !important;
      border: none !important;
      border-radius: 0 !important;
      margin: 0 !important;
      display: flex;
      flex-direction: column;
    }
    .cine iframe, .cine .yt-frame-slot { height: 100% !important; flex: 1; }
    .cine .ctrl { display: none; }
    .cinema-bulb {
      display: none;
      position: fixed;
      top: 18px;
      right: 18px;
      z-index: 10001;
      width: 52px;
      height: 52px;
      border-radius: 50%;
      border: 2px solid #475569;
      background: rgba(15, 23, 42, 0.85);
      color: #64748b;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      padding: 0;
      box-shadow: 0 4px 15px rgba(0, 0, 0, 0.8);
      transition: opacity 0.35s ease, transform 0.25s ease, background 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
    }
    .cine .cinema-bulb {
      display: flex !important;
      opacity: 1 !important;
      pointer-events: auto !important;
    }
    .cine.is-playing .cinema-bulb {
      display: none !important;
      opacity: 0 !important;
      pointer-events: none !important;
      transform: scale(0.85);
    }
    .cinema-bulb svg { width: 26px; height: 26px; fill: currentColor; }
    .cinema-bulb.bulb-on {
      background: radial-gradient(circle, #fef08a 0%, #f59e0b 85%);
      border-color: #fef9c3;
      color: #78350f;
      box-shadow: 0 0 28px #facc15, 0 0 60px rgba(250, 204, 21, 0.85);
      transform: scale(1.12);
    }
    .thinking { display: flex; align-items: center; gap: 8px; color: #00ffff; }
    .dot { width: 7px; height: 7px; background: #00ffff; border-radius: 50%; animation: bounce 1.4s infinite; }
    @keyframes bounce { 0%, 80%, 100% { transform: scale(0); } 40% { transform: scale(1); } }
    .safe {
      font-size: 11px;
      color: #00ff88;
      background: rgba(0, 255, 136, 0.1);
      padding: 3px 8px;
      border-radius: 20px;
      border: 1px solid #00ff88;
      display: inline-block;
      margin-bottom: 4px;
    }
    .webcard {
      background: rgba(16, 16, 42, 0.9);
      border: 1px solid #00ffff;
      border-radius: 12px;
      padding: 10px;
      margin-top: 8px;
    }
    .webcard a {
      color: #00ffff;
      display: inline-block;
      margin-top: 4px;
    }
    .gen-img {
      width: 100%;
      max-height: 360px;
      object-fit: cover;
      border-radius: 10px;
      margin-top: 8px;
      border: 1px solid #8b5cf6;
      display: block;
    }
  </style>
</head>
<body>
  <div class="header">
    <b>NOVA NEON</b>
    <button onclick="borrar()" style="font-size:11px;padding:6px 10px;">Borrar</button>
  </div>
  <div id="chat"></div>
  <div class="inputBar">
    <input id="inp" placeholder="Charlá, pedí un video o generá una imagen..." autocomplete="off">
    <button id="mic" title="Hablar">MIC</button>
    <button id="send">></button>
  </div>

  <script src="https://www.youtube.com/iframe_api"></script>
  <script>
    let hist = JSON.parse(localStorage.getItem('nova_hist') || '[]');
    let ytReady = false;
    const ytPlayers = {};
    const chat = document.getElementById('chat');

    function onYouTubeIframeAPIReady() {
      ytReady = true;
      document.querySelectorAll('.yt[data-vid]').forEach(box => initPlayerForBox(box));
    }

    function escapeHtml(str) {
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function renderMsg(t, q, html = false, save = true) {
      const d = document.createElement('div');
      d.className = 'msg ' + q;
      if (html) d.innerHTML = t;
      else d.textContent = t;
      chat.appendChild(d);
      chat.scrollTop = chat.scrollHeight;
      if (save) {
        hist.push({ t, q, html });
        localStorage.setItem('nova_hist', JSON.stringify(hist));
      }
      if (html) {
        d.querySelectorAll('.yt[data-vid]').forEach(box => initPlayerForBox(box));
      }
      return d;
    }

    function initPlayerForBox(box) {
      if (!ytReady || box.dataset.initialized === '1') return;
      const vid = box.dataset.vid;
      const slot = box.querySelector('.yt-frame-slot');
      if (!vid || !slot) return;
      box.dataset.initialized = '1';
      const playerId = 'player-' + box.id;
      slot.id = playerId;
      ytPlayers[box.id] = new YT.Player(playerId, {
        videoId: vid,
        host: 'https://www.youtube-nocookie.com',
        playerVars: { autoplay: 1, rel: 0, modestbranding: 1, playsinline: 1 },
        events: {
          onStateChange: (event) => {
            if (event.data === YT.PlayerState.PLAYING) {
              box.classList.add('is-playing');
            } else if (
              event.data === YT.PlayerState.PAUSED ||
              event.data === YT.PlayerState.ENDED ||
              event.data === YT.PlayerState.UNSTARTED ||
              event.data === YT.PlayerState.CUED
            ) {
              box.classList.remove('is-playing');
            }
          }
        }
      });
    }

    function enterCine(bid) {
      const box = document.getElementById(bid);
      if (!box) return;
      const bulb = box.querySelector('.cinema-bulb');
      if (bulb) bulb.classList.remove('bulb-on');
      box.classList.remove('is-playing');
      box.classList.add('cine');
      const player = ytPlayers[bid];
      if (player && typeof player.getPlayerState === 'function') {
        if (player.getPlayerState() === YT.PlayerState.PLAYING) box.classList.add('is-playing');
        else box.classList.remove('is-playing');
      }
    }

    function prenderFocoYSalirCine(bid) {
      const box = document.getElementById(bid);
      if (!box) return;
      const bulb = box.querySelector('.cinema-bulb');
      if (bulb) bulb.classList.add('bulb-on');
      setTimeout(() => {
        box.classList.remove('cine');
        box.classList.remove('is-playing');
        if (bulb) bulb.classList.remove('bulb-on');
      }, 350);
    }

    function init() {
      if (hist.length === 0) {
        renderMsg('⚡ Hola, soy Nova Neon. Pedime videos, imágenes o charlemos.', 'nova', false, true);
      } else {
        hist.forEach(x => renderMsg(x.t, x.q, x.html, false));
      }
    }

    function playSafe(id, title, source, legalLink) {
      const bid = 'yt-' + id + '-' + Date.now();
      const bulbSvg = '<svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>';
      const extraHtml = legalLink ? legalLink : '';
      const html = `
        <div><span class="safe">✓ ${escapeHtml(source || 'YouTube')}</span><br>${escapeHtml(title || 'Video')}</div>
        <div class="yt" id="${bid}" data-vid="${escapeHtml(id)}">
          <button class="cinema-bulb" onclick="prenderFocoYSalirCine('${bid}')">${bulbSvg}</button>
          <div class="yt-frame-slot"></div>
          <div class="ctrl">
            <button onclick="enterCine('${bid}')">Cine</button>
            <button onclick="document.getElementById('${bid}').querySelector('iframe')?.requestFullscreen()">Full</button>
            <button onclick="document.getElementById('${bid}').remove()">X</button>
          </div>
        </div>${extraHtml}`;
      renderMsg(html, 'nova', true, true);
    }

    function showThinking() {
      return renderMsg('<div class="thinking"><span>⚡ Nova pensando</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>', 'nova', true, false);
    }

    async function enviar() {
      const inp = document.getElementById('inp');
      const txt = inp.value.trim();
      if (!txt) return;
      renderMsg(txt, 'user');
      inp.value = '';
      const load = showThinking();
      try {
        const r = await fetch('/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: txt })
        });
        const data = await r.json();
        load.remove();
        if (data.ytId) playSafe(data.ytId, data.reply, data.source, data.legalHtml);
        else if (data.progHtml) renderMsg((data.reply || '') + data.progHtml, 'nova', true, true);
        else renderMsg(data.reply || 'Sin respuesta.', 'nova');
      } catch (e) {
        load.remove();
        renderMsg('Error de red', 'nova');
      }
    }

    document.getElementById('send').addEventListener('click', enviar);
    document.getElementById('inp').addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); enviar(); }
    });

    document.getElementById('mic').addEventListener('click', () => {
      const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Rec) { alert('Usá Chrome'); return; }
      const rec = new Rec();
      rec.lang = 'es-AR';
      rec.start();
      rec.onresult = ev => { document.getElementById('inp').value = ev.results[0][0].transcript; enviar(); };
    });

    async function borrar() {
      if (confirm('¿Borrar?')) {
        localStorage.removeItem('nova_hist');
        hist = [];
        chat.innerHTML = '';
        await fetch('/memoria/reset', { method: 'POST' });
        renderMsg('⚡ Nova reiniciada', 'nova');
      }
    }

    init();
  </script>
</body>
</html>
"""

PIPED_SERVERS = [
    "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
    "https://pipedapi.adminforge.de/search?q={}&filter=videos",
    "https://api.piped.private.coffee/search?q={}&filter=videos",
]

INVIDIOUS_SERVERS = [
    "https://inv.nadeko.net/api/v1/search?q={}&type=video",
    "https://yewtu.be/api/v1/search?q={}&type=video",
    "https://vid.puffyan.us/api/v1/search?q={}&type=video",
]


def detectar_modo_duracion(lower: str) -> str:
    if any(w in lower for w in ["corto", "cortos", "30 min", "30 minutos", "media hora", "capitulo", "capítulo", "episodio"]):
        return "corto"
    if any(w in lower for w in ["2 horas", "dos horas", "larga", "largas", "completa", "pelicula", "película"]):
        return "largo"
    return "normal"


def cumple_duracion(dur: int, modo: str) -> bool:
    if modo == "corto":
        return 600 <= dur <= 2700
    if modo == "largo":
        return dur >= 3000
    return dur >= 180


def limpiar_consulta_video(query: str) -> str:
    limpia = re.sub(
        r"\b(poneme|pone|poné|buscame|buscá|busca|traeme|traé|trae|reproducime|reproducí|reproducir|un video de|video de|videos cortos de|video corto de|corto de|una peli de|peli de|pelicula de|película de|de 30 minutos|de 30 min|media hora|youtube)\b",
        " ",
        query.lower(),
    )
    limpia = re.sub(r"\s+", " ", limpia).strip()
    return limpia or query.strip()


def extract_video_id(raw_url: str) -> str:
    if not raw_url:
        return ""
    if "v=" in raw_url:
        return raw_url.split("v=")[-1].split("&")[0]
    return raw_url.rstrip("/").split("/")[-1]


def seleccionar_mejor_candidato(candidatos: list, modo: str):
    if modo == "corto":
        candidatos.sort(key=lambda x: abs(x[2] - 1800))
    elif modo == "largo":
        candidatos.sort(key=lambda x: x[2], reverse=True)
    vid, title, dur = candidatos[0]
    return vid, title, f"NEON {max(1, dur // 60)} min"


def buscar_en_piped(consulta_codificada: str, modo: str):
    for template in PIPED_SERVERS:
        try:
            resp = requests.get(template.format(consulta_codificada), timeout=7)
            if resp.status_code != 200:
                continue
            items = resp.json().get("items", [])[:30]
            candidatos = []
            for item in items:
                if item.get("type") != "stream":
                    continue
                dur = int(item.get("duration") or 0)
                if not cumple_duracion(dur, modo):
                    continue
                vid = extract_video_id(item.get("url", ""))
                if vid:
                    candidatos.append((vid, item.get("title", "Video"), dur))
            if candidatos:
                return seleccionar_mejor_candidato(candidatos, modo)
        except Exception:
            continue
    return None, None, None


def buscar_en_invidious(consulta_codificada: str, modo: str):
    for template in INVIDIOUS_SERVERS:
        try:
            resp = requests.get(template.format(consulta_codificada), timeout=7)
            if resp.status_code != 200:
                continue
            items = resp.json()
            if not isinstance(items, list):
                continue
            candidatos = []
            for item in items[:30]:
                if item.get("type") != "video":
                    continue
                dur = int(item.get("lengthSeconds") or 0)
                if not cumple_duracion(dur, modo):
                    continue
                vid = (item.get("videoId") or "").strip()
                if vid:
                    candidatos.append((vid, item.get("title", "Video"), dur))
            if candidatos:
                return seleccionar_mejor_candidato(candidatos, modo)
        except Exception:
            continue
    return None, None, None


def buscar_youtube_inteligente(query: str, modo: str = "normal"):
    consulta = limpiar_consulta_video(query)
    codificada = urllib.parse.quote(consulta)

    vid, title, source = buscar_en_piped(codificada, modo)
    if vid:
        return vid, title, source

    vid, title, source = buscar_en_invidious(codificada, modo)
    if vid:
        return vid, title, source

    if modo != "normal":
        vid, title, source = buscar_en_piped(codificada, "normal")
        if vid:
            return vid, title, f"{source} (respaldo)"
        vid, title, source = buscar_en_invidious(codificada, "normal")
        if vid:
            return vid, title, f"{source} (respaldo)"

    return None, None, None


def generar_imagen_ia(prompt_img: str):
    if OPENAI_API_KEY:
        try:
            resp = requests.post(
                "https://api.openai.com/v1/images/generations",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-image-1",
                    "prompt": prompt_img,
                    "size": "1024x1024",
                },
                timeout=45,
            )
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                if data:
                    if data[0].get("url"):
                        return data[0]["url"]
                    if data[0].get("b64_json"):
                        return f"data:image/png;base64,{data[0]['b64_json']}"
        except Exception:
            pass

    # Respaldo sin clave vía Pollinations
    encoded = urllib.parse.quote(prompt_img)
    return f"https://image.pollinations.ai/prompt/{encoded}?nologo=true"


def ia_mejorada(prompt: str, mem: dict):
    perfil = mem.get("perfil", {})
    notas = mem.get("notas", [])
    nombre = perfil.get("nombre") or "Yamil"

    system_prompt = (
        f"Sos Nova Neon, una compañera de charla cercana y ágil creada por Yamil. "
        f"Hablás en español rioplatense natural (vos, dale, qué onda, claro), sin sonar robótica ni forzada. "
        f"Conversás con {nombre}. Perfil guardado: {perfil}. Notas recordadas: {notas}. "
        "Respondé con empatía, claridad y buen ritmo: si es charla casual, respondé de forma natural y breve; "
        "si piden algo técnico o ideas, explicá bien ordenado sin relleno innecesario."
    )

    mensajes = [{"role": "system", "content": system_prompt}]
    for turno in mem.get("historial", [])[-12:]:
        mensajes.append({"role": turno["role"], "content": turno["content"]})
    mensajes.append({"role": "user", "content": prompt})

    if OPENAI_API_KEY:
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": mensajes,
                    "temperature": 0.75,
                },
                timeout=20,
            )
            if resp.status_code == 200:
                choices = resp.json().get("choices") or []
                if choices:
                    texto = (choices[0].get("message", {}).get("content") or "").strip()
                    if texto:
                        return texto
        except Exception:
            pass

    for modelo in ("openai", "mistral"):
        try:
            resp = requests.post(
                "https://text.pollinations.ai/openai",
                json={"model": modelo, "messages": mensajes, "temperature": 0.75},
                timeout=15,
            )
            if resp.status_code == 200:
                choices = resp.json().get("choices") or []
                if choices:
                    texto = (choices[0].get("message", {}).get("content") or "").strip()
                    if texto:
                        return texto
        except Exception:
            continue

    if notas:
        return f"Todo bien por acá, {nombre}. Me acuerdo de lo que anotamos ({notas[-1]}), aunque ahora el servidor tardó un toque en responder. ¿Probamos de nuevo?"
    return f"Todo bien por acá, {nombre}. El servicio tardó un poco en responder ahora mismo; volvé a mandarme el mensaje y lo charlamos."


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
    lower = msg.lower()
    if not msg:
        return jsonify({"reply": "Decime algo y arranquemos."})

    mem = cargar_memoria()

    if lower.startswith("me llamo "):
        nombre = msg[9:].strip()
        mem["perfil"]["nombre"] = nombre
        guardar_memoria(mem)
        return jsonify({"reply": f"¡Anotado! De ahora en más te digo {nombre}."})

    for prefijo in ["recorda que ", "recordá que ", "acordate que ", "guarda que ", "guardá que "]:
        if lower.startswith(prefijo):
            nota = msg[len(prefijo):].strip()
            if nota and nota not in mem["notas"]:
                mem["notas"].append(nota)
                mem["notas"] = mem["notas"][-30:]
                guardar_memoria(mem)
            return jsonify({"reply": f"Listo, lo guardé en mi memoria: «{nota}»."})

    if any(w in lower for w in ["generar imagen", "genera una imagen", "generá una imagen", "crea una imagen", "creá una imagen", "dibuja ", "dibujá ", "dibujar "]):
        img_url = generar_imagen_ia(msg)
        if img_url:
            url_segura = img_url.replace('"', "&quot;")
            html_img = (
                f'<div class="webcard">🖼️ <b>Imagen generada</b><br>'
                f'<img src="{url_segura}" alt="Imagen generada" class="gen-img"></div>'
            )
            return jsonify({"reply": "Acá tenés la imagen:", "progHtml": html_img})
        return jsonify({"reply": "No pude generar la imagen en este momento."})

    if any(
        w in lower
        for w in [
            "video", "peli", "pelicula", "película", "poner ", "poneme",
            "reproducir", "youtube", "terror", "coreana", "spider", "vengadores",
            "avengers", "serie", "corto", "cortos", "30 min", "30 minutos", "capitulo", "capítulo"
        ]
    ):
        modo = detectar_modo_duracion(lower)
        vid, title, source = buscar_youtube_inteligente(msg, modo=modo)
        consulta_limpia = limpiar_consulta_video(msg)
        q_enc = urllib.parse.quote(consulta_limpia)
        msg_seguro = consulta_limpia.replace("<", "&lt;").replace(">", "&gt;")

        legal_html = (
            f'<div class="webcard">🎬 <b>{msg_seguro}</b><br>'
            f'Dónde consultar:<br>'
            f'<a href="https://www.justwatch.com/ar/buscar?q={q_enc}" target="_blank" rel="noopener noreferrer">JustWatch Argentina</a><br>'
            f'<a href="https://www.themoviedb.org/search?query={q_enc}" target="_blank" rel="noopener noreferrer">TMDB</a></div>'
        )

        if vid:
            return jsonify({
                "ytId": vid,
                "reply": title,
                "source": source,
                "legalHtml": legal_html,
            })
        return jsonify({
            "reply": f"No encontré un video disponible ahora mismo para «{msg_seguro}», pero acá tenés dónde buscarlo:",
            "progHtml": legal_html,
        })

    ai_reply = ia_mejorada(msg, mem)
    mem["historial"].append({"role": "user", "content": msg})
    mem["historial"].append({"role": "assistant", "content": ai_reply})
    mem["historial"] = mem["historial"][-24:]
    guardar_memoria(mem)
    return jsonify({"reply": ai_reply})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)