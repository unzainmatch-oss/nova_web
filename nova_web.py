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
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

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
                    "historial": d.get("historial", []),
                }
        except Exception:
            return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}


def guardar_memoria(data):
    with MEMORIA_LOCK:
        tmp = f"{MEMORIA_FILE}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, MEMORIA_FILE)


HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Nova Neon V20</title>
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
    .attachBar {
      display: none;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      background: rgba(18, 18, 38, 0.96);
      border-top: 1px solid #8b5cf6;
      flex-wrap: wrap;
      z-index: 2;
    }
    .attachBar.active { display: flex; }
    .attachBar img {
      width: 44px;
      height: 44px;
      object-fit: cover;
      border-radius: 8px;
      border: 1px solid #00ffff;
    }
    select {
      padding: 8px 10px;
      border-radius: 10px;
      border: 1px solid #00ffff;
      background: #1c1c30;
      color: #fff;
      font-size: 12px;
      outline: none;
    }
    .inputBar {
      display: flex;
      gap: 6px;
      padding: 10px 12px;
      background: rgba(13, 13, 26, 0.95);
      border-top: 2px solid #00ffff;
      box-shadow: 0 -5px 20px rgba(0, 255, 255, 0.25);
      z-index: 2;
      flex-wrap: wrap;
    }
    input {
      flex: 1;
      min-width: 130px;
      padding: 12px 14px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: #1c1c30;
      color: #fff;
      outline: none;
      font-size: 15px;
    }
    input:focus { border-color: #00ffff; }
    button {
      padding: 11px 14px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: linear-gradient(135deg, #6d28d9, #4c1d95);
      color: #fff;
      font-weight: bold;
      cursor: pointer;
    }
    #mic { background: #1e293b; border-color: #00ffff; }
    #mic.listening {
      background: linear-gradient(135deg, #dc2626, #991b1b);
      border-color: #ff6b6b;
      box-shadow: 0 0 14px #ef4444;
    }
    #btnFoto { background: #1e1b4b; border-color: #00ffff; }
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
      object-fit: contain;
      background: #090916;
      border-radius: 10px;
      margin-top: 8px;
      border: 1px solid #8b5cf6;
      display: block;
    }
    .prev-img {
      max-width: 200px;
      border-radius: 10px;
      border: 1px solid #00ffff;
      margin-top: 6px;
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

  <div class="attachBar" id="attachBar">
    <img id="attachThumb" src="" alt="preview">
    <span id="attachName" style="font-size:12px;color:#00ffff;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">Foto lista</span>
    <select id="estiloSelect" title="Estilo rápido">
      <option value="">Estilo: Normal</option>
      <option value="neon">Neón</option>
      <option value="epico">Épico / Oscuro</option>
      <option value="anime">Anime</option>
      <option value="lapiz">Lápiz</option>
      <option value="cyberpunk">Cyberpunk</option>
    </select>
    <button onclick="limpiarAdjunto()" style="padding:6px 10px;font-size:11px">Quitar</button>
  </div>

  <div class="inputBar">
    <input type="file" id="fileInput" accept="image/*" style="display:none">
    <button id="btnFoto" title="Subir foto">📷</button>
    <input id="inp" placeholder="Charlá, pedí un video, creá o editá una foto..." autocomplete="off">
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
        try { localStorage.setItem('nova_hist', JSON.stringify(hist.slice(-30))); } catch (e) {}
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
        renderMsg('⚡ Hola, soy Nova Neon. Pedime videos, creá imágenes o subí una foto para editar.', 'nova', false, true);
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

    function showThinking(texto = '⚡ Nova pensando') {
      return renderMsg(`<div class="thinking"><span>${escapeHtml(texto)}</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>`, 'nova', true, false);
    }

    const fileInput = document.getElementById('fileInput');
    const btnFoto = document.getElementById('btnFoto');
    const attachBar = document.getElementById('attachBar');
    const attachThumb = document.getElementById('attachThumb');
    const attachName = document.getElementById('attachName');
    const estiloSelect = document.getElementById('estiloSelect');

    btnFoto.addEventListener('click', () => fileInput.click());

    function comprimirImagenFile(file, maxSide = 768, quality = 0.8) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onerror = reject;
        reader.onload = () => {
          const img = new Image();
          img.onerror = reject;
          img.onload = () => {
            let w = img.width;
            let h = img.height;
            if (w > maxSide || h > maxSide) {
              if (w >= h) {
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
      if (!file) return;
      attachName.textContent = 'Optimizando foto...';
      attachBar.classList.add('active');
      try {
        fotoAdjuntaDataUrl = await comprimirImagenFile(file, 768, 0.8);
        attachThumb.src = fotoAdjuntaDataUrl;
        attachName.textContent = file.name;
      } catch (e) {
        limpiarAdjunto();
        renderMsg('No pude leer esa imagen. Probá con otra foto.', 'nova');
      }
    });

    function limpiarAdjunto() {
      fotoAdjuntaDataUrl = null;
      fileInput.value = '';
      estiloSelect.value = '';
      attachBar.classList.remove('active');
    }

    async function enviar() {
      const inp = document.getElementById('inp');
      const txt = inp.value.trim();
      const imgActual = fotoAdjuntaDataUrl;
      const estiloActual = estiloSelect.value;

      if (!txt && !imgActual) return;

      const etiquetaEstilo = estiloActual ? ` [Estilo: ${estiloSelect.options[estiloSelect.selectedIndex].text}]` : '';
      if (imgActual) {
        const userHtml = `${txt ? escapeHtml(txt) : 'Editar foto'}${escapeHtml(etiquetaEstilo)}<br><img class="prev-img" src="${imgActual}" alt="Foto enviada">`;
        renderMsg(userHtml, 'user', true, true);
      } else {
        renderMsg(`${txt}${escapeHtml(etiquetaEstilo)}`, 'user');
      }

      inp.value = '';
      limpiarAdjunto();

      const load = showThinking(imgActual ? '⚡ Nova editando tu foto' : '⚡ Nova pensando');
      try {
        const r = await fetch('/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: txt || 'Editá esta foto manteniendo el sujeto principal',
            image: imgActual || null,
            style: estiloActual || ''
          })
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

    const micBtn = document.getElementById('mic');
    micBtn.addEventListener('click', () => {
      const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Rec) { alert('Usá Chrome'); return; }
      const rec = new Rec();
      rec.lang = 'es-AR';
      micBtn.classList.add('listening');
      rec.onend = () => micBtn.classList.remove('listening');
      rec.onerror = () => micBtn.classList.remove('listening');
      rec.start();
      rec.onresult = ev => {
        document.getElementById('inp').value = ev.results[0][0].transcript;
        enviar();
      };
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


def limpiar_prompt_escena(texto_es: str) -> str:
    limpio = re.sub(
        r"^(crea|creá|crear|genera|generá|generar|haz|haceme|dibuja|dibujá)\s+(una?\s+)?(imagen|video|foto)\s+(de\s+)?",
        "",
        texto_es.strip(),
        flags=re.IGNORECASE,
    ).strip() or texto_es.strip()

    limpio = re.sub(
        r"\b(sangre|cuerpos sin vida|cadáveres|cadaveres|muerto|muertos|matanza)\b",
        "crimson glow and dark battlefield",
        limpio,
        flags=re.IGNORECASE,
    )
    return limpio


def editar_foto_pillow(image_data_url: str, estilo_key: str = "neon") -> str:
    _, b64_data = image_data_url.split(",", 1)
    img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGB")

    if estilo_key == "lapiz":
        gris = img.convert("L").filter(ImageFilter.CONTOUR)
        out_io = io.BytesIO()
        gris.convert("RGB").save(out_io, format="JPEG", quality=88)
        return "data:image/jpeg;base64," + base64.b64encode(out_io.getvalue()).decode("utf-8")

    bordes = img.filter(ImageFilter.FIND_EDGES)
    bordes = ImageEnhance.Brightness(bordes).enhance(2.2)
    bordes = ImageEnhance.Contrast(bordes).enhance(1.8)
    bordes_brillo = bordes.filter(ImageFilter.GaussianBlur(radius=3))

    r, g, b = bordes_brillo.split()
    if estilo_key == "cyberpunk":
        neon_layer = Image.merge("RGB", (b.point(lambda x: min(255, int(x * 1.3))), r.point(lambda x: min(255, int(x * 0.6))), b))
    else:
        neon_layer = Image.merge("RGB", (r.point(lambda x: min(255, int(x * 1.2))), g, b.point(lambda x: min(255, int(x * 1.4)))))

    base_ajustada = ImageEnhance.Brightness(img).enhance(0.78 if estilo_key != "anime" else 1.05)
    base_ajustada = ImageEnhance.Contrast(base_ajustada).enhance(1.25)
    resultado = Image.blend(base_ajustada, neon_layer, alpha=0.45)
    resultado = ImageEnhance.Color(resultado).enhance(1.45 if estilo_key == "anime" else 1.2)

    out_io = io.BytesIO()
    resultado.save(out_io, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(out_io.getvalue()).decode("utf-8")


def editar_foto_ia(image_data_url: str, instruccion_es: str, estilo_key: str = "") -> tuple[str, str]:
    estilo_desc = ESTILOS_PROMPTS.get(estilo_key, ESTILOS_PROMPTS[""])
    prompt_edit = f"{limpiar_prompt_escena(instruccion_es)}. {estilo_desc}".strip()

    if OPENAI_API_KEY:
        try:
            _, b64_data = image_data_url.split(",", 1)
            raw_bytes = base64.b64decode(b64_data)
            resp = requests.post(
                "https://api.openai.com/v1/images/edits",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                files={"image": ("foto.jpg", io.BytesIO(raw_bytes), "image/jpeg")},
                data={"model": "gpt-image-1", "prompt": prompt_edit, "size": "1024x1024"},
                timeout=45,
            )
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                if data:
                    if data[0].get("b64_json"):
                        return f"data:image/png;base64,{data[0]['b64_json']}", "OpenAI Edit"
                    if data[0].get("url"):
                        return data[0]["url"], "OpenAI Edit"
        except Exception:
            pass

    return editar_foto_pillow(image_data_url, estilo_key or "neon"), f"Nova Local ({(estilo_key or 'neón').upper()})"


def generar_imagen_ia(prompt_img: str, estilo_key: str = "") -> tuple[str, str]:
    estilo_desc = ESTILOS_PROMPTS.get(estilo_key, ESTILOS_PROMPTS[""])
    prompt_final = f"{limpiar_prompt_escena(prompt_img)}. {estilo_desc}".strip()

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
                    "prompt": prompt_final,
                    "size": "1024x1024",
                },
                timeout=45,
            )
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                if data:
                    if data[0].get("url"):
                        return data[0]["url"], "OpenAI Studio"
                    if data[0].get("b64_json"):
                        return f"data:image/png;base64,{data[0]['b64_json']}", "OpenAI Studio"
        except Exception:
            pass

    encoded = urllib.parse.quote(prompt_final)
    return f"https://image.pollinations.ai/prompt/{encoded}?nologo=true", "Pollinations"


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


def es_pedido_de_creacion(texto: str) -> bool:
    if re.match(r"^\s*(crea|creá|crear|genera|generá|generar|haz|haceme|dibuja|dibujá)\b", texto):
        return True
    claves = [
        "generar imagen", "genera una imagen", "generá una imagen",
        "crea una imagen", "creá una imagen", "crear imagen",
        "dibuja ", "dibujá ", "dibujar "
    ]
    return any(k in texto for k in claves)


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
    lower = msg.lower()

    if not msg and not img_data_url:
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

    if img_data_url and img_data_url.startswith("data:image/"):
        img_url, motor = editar_foto_ia(img_data_url, msg or "Editá esta foto", estilo_key)
        url_segura = img_url.replace('"', "&quot;")
        motor_seguro = motor.replace("<", "&lt;").replace(">", "&gt;")
        html_img = (
            f'<div class="webcard">🎨 <b>Foto editada ({motor_seguro})</b><br>'
            f'<img src="{url_segura}" alt="Foto editada" class="gen-img"></div>'
        )
        return jsonify({"reply": "Acá tenés tu foto editada:", "progHtml": html_img})

    if es_pedido_de_creacion(lower):
        img_url, motor = generar_imagen_ia(msg, estilo_key)
        if img_url:
            url_segura = img_url.replace('"', "&quot;")
            motor_seguro = motor.replace("<", "&lt;").replace(">", "&gt;")
            extra_txt = " (Nova genera imágenes; acá tenés la escena)" if "video" in lower else ""
            html_img = (
                f'<div class="webcard">🖼️ <b>Imagen generada ({motor_seguro})</b><br>'
                f'<img src="{url_segura}" alt="Imagen generada" class="gen-img"></div>'
            )
            return jsonify({"reply": f"Acá tenés la imagen{extra_txt}:", "progHtml": html_img})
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