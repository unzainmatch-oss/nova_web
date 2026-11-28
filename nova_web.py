import os
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nova Neon V15.1</title>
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
      line-height: 1.45;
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
    input:focus {
      border-color: #00ffff;
    }
    button {
      padding: 12px 16px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: linear-gradient(135deg, #6d28d9, #4c1d95);
      color: #fff;
      font-weight: bold;
      cursor: pointer;
    }
    #mic {
      background: #1e293b;
      border-color: #00ffff;
    }
    .yt {
      background: #000;
      border-radius: 12px;
      overflow: hidden;
      margin-top: 8px;
      border: 2px solid #00ffff;
      position: relative;
    }
    .yt iframe,
    .yt .yt-frame-slot {
      width: 100%;
      height: 240px;
      border: none;
      display: block;
    }
    .yt .ctrl {
      display: flex;
      gap: 6px;
      padding: 8px;
      background: #111;
    }

    /* MODO CINE */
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
    .cine iframe,
    .cine .yt-frame-slot {
      height: 100% !important;
      flex: 1;
    }
    /* Ocultar barra inferior normal en modo cine para que sea inmersivo */
    .cine .ctrl {
      display: none;
    }

    /* BOTÓN FOCO (SOLO VISIBLE EN MODO CINE Y CUANDO NO REPRODUCE) */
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
      display: flex;
    }
    /* Cuando el video está reproduciéndose, el foco desaparece */
    .cine.is-playing .cinema-bulb {
      opacity: 0;
      pointer-events: none;
      transform: scale(0.85);
    }
    /* Estado apagado (en pausa / reposo) */
    .cinema-bulb svg {
      width: 26px;
      height: 26px;
      fill: currentColor;
      transition: filter 0.25s ease, color 0.25s ease;
    }
    /* Estado encendido al hacer clic antes de salir del modo cine */
    .cinema-bulb.bulb-on {
      background: radial-gradient(circle, #fef08a 0%, #f59e0b 85%);
      border-color: #fef9c3;
      color: #78350f;
      box-shadow: 0 0 28px #facc15, 0 0 60px rgba(250, 204, 21, 0.85);
      transform: scale(1.12);
    }
    .cinema-bulb.bulb-on svg {
      filter: drop-shadow(0 0 6px #fff);
    }

    .thinking {
      display: flex;
      align-items: center;
      gap: 8px;
      color: #00ffff;
    }
    .dot {
      width: 7px;
      height: 7px;
      background: #00ffff;
      border-radius: 50%;
      animation: bounce 1.4s infinite;
    }
    @keyframes bounce {
      0%, 80%, 100% { transform: scale(0); }
      40% { transform: scale(1); }
    }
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
    .codebox {
      background: #08081a;
      border: 2px solid #00ffff;
      border-radius: 12px;
      padding: 14px;
      font-size: 12px;
      margin-top: 10px;
      white-space: pre-wrap;
      color: #a5f3fc;
      font-family: monospace;
      box-shadow: 0 0 20px rgba(0, 255, 255, 0.25);
      max-height: 420px;
      overflow-y: auto;
    }
    .progTitle {
      color: #ff00ff;
      font-family: 'Orbitron', sans-serif;
      font-size: 13px;
      margin-bottom: 6px;
    }
    .creatorBadge {
      font-size: 10px;
      color: #000;
      background: linear-gradient(90deg, #ff0, #f0f);
      padding: 3px 8px;
      border-radius: 10px;
      font-weight: 900;
    }
  </style>
</head>
<body>
  <div class="header">
    <b>NOVA NEON V15.1</b>
    <button onclick="borrar()" style="font-size:11px;padding:6px 10px;">Borrar</button>
  </div>
  <div id="chat"></div>
  <div class="inputBar">
    <input id="inp" placeholder="Escribí un mensaje o pedí un video..." autocomplete="off">
    <button id="mic" title="Hablar">MIC</button>
    <button id="send">></button>
  </div>

  <script src="https://www.youtube.com/iframe_api"></script>
  <script>
    let hist = JSON.parse(localStorage.getItem('nova_hist') || '[]');
    let mem = JSON.parse(localStorage.getItem('nova_mem') || '{}');
    let ytReady = false;
    const ytPlayers = {};
    const chat = document.getElementById('chat');

    function onYouTubeIframeAPIReady() {
      ytReady = true;
      document.querySelectorAll('.yt[data-vid]').forEach(box => {
        initPlayerForBox(box);
      });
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
        playerVars: {
          autoplay: 1,
          rel: 0,
          modestbranding: 1,
          playsinline: 1
        },
        events: {
          onStateChange: (event) => {
            if (event.data === YT.PlayerState.PLAYING) {
              box.classList.add('is-playing');
            } else if (
              event.data === YT.PlayerState.PAUSED ||
              event.data === YT.PlayerState.ENDED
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
      box.classList.add('cine');

      const player = ytPlayers[bid];
      if (player && typeof player.getPlayerState === 'function') {
        const state = player.getPlayerState();
        if (state === YT.PlayerState.PLAYING) {
          box.classList.add('is-playing');
        } else {
          box.classList.remove('is-playing');
        }
      }
    }

    function prenderFocoYSalirCine(bid) {
      const box = document.getElementById(bid);
      if (!box) return;
      const bulb = box.querySelector('.cinema-bulb');
      if (bulb) {
        bulb.classList.add('bulb-on');
      }
      setTimeout(() => {
        box.classList.remove('cine');
        if (bulb) bulb.classList.remove('bulb-on');
      }, 320);
    }

    function init() {
      if (hist.length === 0) {
        renderMsg('⚡ Hola, soy Nova Neon V15.1. ¿En qué te ayudo hoy?', 'nova', false, true);
      } else {
        hist.forEach(x => renderMsg(x.t, x.q, x.html, false));
      }
    }

    function playSafe(id, title, source) {
      const bid = 'yt-' + id + '-' + Date.now();
      const safeTitle = escapeHtml(title || 'Video');
      const safeSource = escapeHtml(source || 'YouTube');
      const bulbSvg = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/>
        </svg>`;
      const html = `
        <div><span class="safe">✓ ${safeSource}</span><br>${safeTitle}</div>
        <div class="yt" id="${bid}" data-vid="${escapeHtml(id)}">
          <button class="cinema-bulb" title="Prender luz y salir del modo cine" onclick="prenderFocoYSalirCine('${bid}')">
            ${bulbSvg}
          </button>
          <div class="yt-frame-slot"></div>
          <div class="ctrl">
            <button onclick="enterCine('${bid}')">Cine</button>
            <button onclick="document.getElementById('${bid}').querySelector('iframe')?.requestFullscreen()">Full</button>
            <button onclick="document.getElementById('${bid}').remove()">X</button>
          </div>
        </div>`;
      renderMsg(html, 'nova', true, true);
    }

    function showThinking() {
      return renderMsg(
        '<div class="thinking"><span>⚡ Nova pensando</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>',
        'nova', true, false
      );
    }

    async function enviar() {
      const inp = document.getElementById('inp');
      const txt = inp.value.trim();
      if (!txt) return;

      if (txt.toLowerCase().startsWith('me llamo ')) {
        const n = txt.slice(9).trim();
        mem.nombre = n;
        localStorage.setItem('nova_mem', JSON.stringify(mem));
        renderMsg(txt, 'user');
        renderMsg(`¡Perfecto, ${n}! Ya lo guardé en mi memoria.`, 'nova');
        inp.value = '';
        return;
      }

      renderMsg(txt, 'user');
      inp.value = '';
      const load = showThinking();

      try {
        const r = await fetch('/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: txt, memoria: mem })
        });
        const data = await r.json();
        load.remove();

        if (data.ytId) {
          playSafe(data.ytId, data.reply, data.source);
        } else if (data.progHtml) {
          renderMsg(escapeHtml(data.reply || '') + data.progHtml, 'nova', true);
        } else {
          renderMsg(data.reply || 'Sin respuesta.', 'nova');
        }
      } catch (e) {
        load.remove();
        renderMsg('Error de red al conectar con Nova.', 'nova');
      }
    }

    document.getElementById('send').addEventListener('click', enviar);
    document.getElementById('inp').addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        enviar();
      }
    });

    document.getElementById('mic').addEventListener('click', () => {
      const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Rec) {
        alert('Usá Google Chrome para dictado por voz.');
        return;
      }
      const rec = new Rec();
      rec.lang = 'es-AR';
      rec.start();
      rec.onresult = ev => {
        document.getElementById('inp').value = ev.results[0][0].transcript;
        enviar();
      };
    });

    function borrar() {
      if (confirm('¿Borrar historial y memoria local?')) {
        localStorage.removeItem('nova_hist');
        localStorage.removeItem('nova_mem');
        hist = [];
        mem = {};
        chat.innerHTML = '';
        renderMsg('⚡ Nova reiniciada.', 'nova');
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


def extract_video_id(raw_url: str) -> str:
    if not raw_url:
        return ""
    if "v=" in raw_url:
        return raw_url.split("v=")[-1].split("&")[0]
    return raw_url.rstrip("/").split("/")[-1]


def buscar_youtube_largo(query: str, solo_largas: bool = False):
    for template in PIPED_SERVERS:
        try:
            url = template.format(urllib.parse.quote(query))
            resp = requests.get(url, timeout=8)
            if resp.status_code != 200:
                continue
            items = resp.json().get("items", [])[:25]
            candidates = []
            for item in items:
                if item.get("type") != "stream":
                    continue
                dur = int(item.get("duration") or 0)
                if solo_largas and dur < 3000:
                    continue
                vid = extract_video_id(item.get("url", ""))
                if vid:
                    candidates.append((vid, item.get("title", "Video"), dur))
            if candidates:
                candidates.sort(key=lambda x: x[2], reverse=True)
                best_id, best_title, best_dur = candidates[0]
                mins = best_dur // 60
                return best_id, best_title, f"NEON {mins} min"
        except requests.RequestException:
            continue
    return None, None, None


def ia_mejorada(prompt: str, memoria: dict):
    system_prompt = (
        "Sos Nova Neon, un asistente creado por Yamil. "
        f"Memoria del usuario: {memoria}. "
        "Pensá paso a paso qué necesita el usuario, respondé claro, directo y en español argentino."
    )
    try:
        resp = requests.post(
            "https://text.pollinations.ai/openai",
            json={
                "model": "openai",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            choices = data.get("choices") or []
            if choices:
                return choices[0]["message"]["content"]
    except requests.RequestException:
        pass
    return None


@app.route("/")
def index():
    return HTML_PAGE


@app.route("/chat", methods=["POST"])
def chat_api():
    body = request.get_json(silent=True) or {}
    msg = (body.get("message") or "").strip()
    mem = body.get("memoria") if isinstance(body.get("memoria"), dict) else {}
    lower = msg.lower()

    if not msg:
        return jsonify({"reply": "Escribí algo para que pueda ayudarte."})

    es_creador = any(
        phrase in lower
        for phrase in ["soy tu programador", "soy tu creador", "modo programador"]
    ) or (mem.get("nombre", "").strip().lower() == "yamil" and "codigo" in lower)

    pide_codigo = any(
        k in lower
        for k in [
            "escribir todo tu codigo",
            "dame todo tu codigo",
            "codigo mejorado",
            "dame tu codigo",
            "cambiar lo que esta mal",
        ]
    )

    if es_creador and pide_codigo:
        prog_html = """
        <div class="codebox">
          <div class="progTitle">🔓 ACCESO DE CREADOR CONFIRMADO</div>
          <span class="creatorBadge">CREADOR: YAMIL</span> — Modo programador activo.<br><br>
          <b>Mejoras aplicadas en V15.1:</b><br>
          • Modo cine con foco inteligente que desaparece al reproducir y reaparece en pausa.<br>
          • Al tocar el foco, se ilumina y sale del modo cine automáticamente.
        </div>
        """
        return jsonify({
            "reply": "Acceso concedido. Acá tenés el resumen:",
            "progHtml": prog_html,
        })

    pide_video = any(w in lower for w in ["video", "peli", "pelicula", "película", "poner ", "reproducir", "youtube"])
    if pide_video:
        solo_largas = any(w in lower for w in ["2 horas", "dos horas", "larga", "largas", "pelicula", "película"])
        vid, title, source = buscar_youtube_largo(msg, solo_largas=solo_largas)
        if vid:
            return jsonify({"ytId": vid, "reply": title, "source": source})
        return jsonify({"reply": "No encontré un video disponible ahora mismo. Probá con otro término."})

    ai_reply = ia_mejorada(msg, mem)
    if ai_reply:
        return jsonify({"reply": ai_reply})

    return jsonify({"reply": "Tuve un problema para responder en este momento. Intentá de nuevo en unos segundos."})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)