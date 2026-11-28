import os
import re
from urllib.parse import quote
from flask import Flask, jsonify, render_template_string, request
import requests

app = Flask(__name__)

# Opcional: si configurás GEMINI_API_KEY en tu entorno, Nova responderá noticias,
# preguntas generales y cosas que no sepa con mayor detalle.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NOVA</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{
  display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;
  padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed
}
.brand{font-weight:900;letter-spacing:1.5px;color:#fff}
.top-actions{display:flex;gap:8px;align-items:center}
.btn-top{
  background:#252040;border:1px solid #7c3aed;padding:7px 12px;
  border-radius:12px;color:white;font-weight:bold;cursor:pointer;font-size:13px
}
.foquito{
  display:inline-flex;align-items:center;gap:6px;
  padding:7px 12px;border-radius:12px;cursor:pointer;font-weight:bold;font-size:13px;
  border:2px solid #7c3aed;transition:all .2s ease
}
/* Foquito apagado (fuera del modo cine) */
.foquito.off{
  background:#1a1230;color:#c4b5fd;box-shadow:none
}
/* Foquito prendido (dentro del modo cine -> al apretarlo se apaga y sale del modo cine) */
.foquito.on{
  background:#facc15;color:#1a1230;border-color:#fef08a;
  box-shadow:0 0 16px rgba(250,204,21,.85)
}

/* MODO CINE */
#cinemaStage{
  display:none;flex-direction:column;gap:8px;
  padding:12px;background:#090514;border-bottom:2px solid #7c3aed
}
body.cinema-mode #cinemaStage{display:flex}
body.cinema-mode .chat{max-height:28vh;overflow-y:auto}
.cinema-bar{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.cinema-frame{
  width:100%;height:55vh;min-height:250px;
  border:2px solid #7c3aed;border-radius:12px;background:#000
}
.cinema-placeholder{
  width:100%;height:55vh;min-height:250px;
  border:2px dashed #7c3aed;border-radius:12px;
  display:flex;flex-direction:column;justify-content:center;align-items:center;
  text-align:center;padding:16px;background:#140d29;color:#ddd6fe
}

.chat{padding:10px;padding-bottom:95px}
.msg{max-width:85%;padding:12px;border-radius:16px;margin:8px 0;line-height:1.4;white-space:pre-wrap}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040;border:1px solid rgba(124,58,237,.45)}
.thinking{color:#00d0a0;font-style:italic}
.links{margin-top:8px;display:flex;gap:8px;flex-wrap:wrap}
.links a{
  color:#00d0a0;text-decoration:none;font-size:13px;font-weight:bold;
  background:#1a1230;border:1px solid #00d0a0;padding:5px 10px;border-radius:10px
}

.bar{
  position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;
  padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed
}
input{
  flex:1;background:#1e1a36;border:2px solid #7c3aed;
  border-radius:12px;padding:10px;color:white;outline:none
}
button{border-radius:12px;padding:10px 14px;border:none;font-weight:bold;cursor:pointer}
.btn-mic{background:#00d0a0;color:black}
.btn-mic.listening{background:#ef4444;color:white}
.btn-send{background:#7c3aed;color:white}
</style>
</head>
<body>

<div class="header">
  <span class="brand">NOVA</span>
  <div class="top-actions">
    <button id="foquitoBtn" class="foquito off" onclick="toggleCinema()">
      <span id="foquitoIcon">💡</span>
      <span id="foquitoLabel">Cine OFF</span>
    </button>
    <button class="btn-top" id="vozBtn" onclick="toggleVoz()">🔊 Voz ON</button>
    <button class="btn-top" onclick="borrarChat()">Borrar</button>
  </div>
</div>

<div id="cinemaStage">
  <div class="cinema-bar">
    <strong id="cinemaTitle">🎬 Modo Cine</strong>
    <div style="display:flex;gap:8px">
      <button class="btn-top" onclick="toggleFullscreen()">⛶ Pantalla completa</button>
      <button class="btn-top" onclick="setCinemaMode(false)">Salir</button>
    </div>
  </div>
  <div id="cinemaContent">
    <div class="cinema-placeholder">
      Pedile a Nova que busque algo en YouTube o Google, o activá Pantalla Completa.
    </div>
  </div>
</div>

<div id="chat" class="chat"></div>

<div class="bar">
  <button id="micBtn" class="btn-mic" onclick="escuchar()">🎤</button>
  <input id="txt" placeholder="Hablá o escribí..." onkeydown="if(event.key==='Enter')enviar()">
  <button class="btn-send" onclick="enviar()"> &gt; </button>
</div>

<script>
let vozActiva = true;
let cinemaActivo = false;
let recognition = null;
const STORAGE_KEY = "nova_chat_v1";

function setCinemaMode(active){
  cinemaActivo = active;
  document.body.classList.toggle("cinema-mode", active);
  const btn = document.getElementById("foquitoBtn");
  const label = document.getElementById("foquitoLabel");

  // Foquito apagado fuera del modo cine; prendido dentro del modo cine (al apretarlo sale)
  if(active){
    btn.classList.remove("off");
    btn.classList.add("on");
    label.textContent = "Apagar (Salir)";
  } else {
    btn.classList.remove("on");
    btn.classList.add("off");
    label.textContent = "Cine OFF";
    if(document.fullscreenElement){
      document.exitFullscreen().catch(()=>{});
    }
  }
}

function toggleCinema(){
  setCinemaMode(!cinemaActivo);
}

function toggleFullscreen(){
  const stage = document.getElementById("cinemaStage");
  if(!document.fullscreenElement){
    (stage.requestFullscreen || stage.webkitRequestFullscreen || stage.msRequestFullscreen).call(stage).catch(()=>{});
  } else {
    document.exitFullscreen().catch(()=>{});
  }
}

function toggleVoz(){
  vozActiva = !vozActiva;
  document.getElementById("vozBtn").textContent = vozActiva ? "🔊 Voz ON" : "🔇 Voz OFF";
  if(!vozActiva && "speechSynthesis" in window){
    window.speechSynthesis.cancel();
  }
}

function hablar(texto){
  if(!vozActiva || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(texto);
  u.lang = "es-AR";
  window.speechSynthesis.speak(u);
}

function escuchar(){
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){
    addMsg("Tu navegador no soporta voz. Probá con Chrome o Edge.", "bot");
    return;
  }
  const btn = document.getElementById("micBtn");
  recognition = new SR();
  recognition.lang = "es-AR";
  recognition.interimResults = false;
  btn.classList.add("listening");
  btn.textContent = "⏹";

  recognition.onresult = (e) => {
    document.getElementById("txt").value = e.results[0][0].transcript;
    enviar();
  };
  recognition.onerror = () => {
    btn.classList.remove("listening");
    btn.textContent = "🎤";
  };
  recognition.onend = () => {
    btn.classList.remove("listening");
    btn.textContent = "🎤";
  };
  recognition.start();
}

function renderMsg(item, persist = true){
  const d = document.createElement("div");
  d.className = "msg " + item.who;
  d.textContent = item.text;

  if(item.youtube_url || item.google_url){
    const box = document.createElement("div");
    box.className = "links";
    if(item.youtube_url){
      const a = document.createElement("a");
      a.href = item.youtube_url;
      a.target = "_blank";
      a.rel = "noopener";
      a.textContent = "YouTube";
      box.appendChild(a);
    }
    if(item.google_url){
      const a = document.createElement("a");
      a.href = item.google_url;
      a.target = "_blank";
      a.rel = "noopener";
      a.textContent = "Google";
      box.appendChild(a);
    }
    d.appendChild(box);
  }

  document.getElementById("chat").appendChild(d);
  window.scrollTo(0, document.body.scrollHeight);

  if(persist){
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    saved.push(item);
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(saved.slice(-40))); } catch (_) {}
  }
  return d;
}

function addMsg(text, who, extra = {}){
  return renderMsg({ text, who, ...extra }, true);
}

function actualizarCine(data){
  if(data.open_cinema){
    setCinemaMode(true);
  }
  if(data.youtube_query){
    document.getElementById("cinemaTitle").textContent = "🎬 YouTube: " + data.youtube_query;
    const src = "https://www.youtube.com/embed?listType=search&list=" + encodeURIComponent(data.youtube_query);
    document.getElementById("cinemaContent").innerHTML =
      `<iframe class="cinema-frame" src="${src}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
  } else if(data.google_query){
    document.getElementById("cinemaTitle").textContent = "🌐 Google: " + data.google_query;
    document.getElementById("cinemaContent").innerHTML =
      `<div class="cinema-placeholder">
         <p style="margin-bottom:10px"><b>${data.google_query}</b></p>
         <a href="${data.google_url}" target="_blank" rel="noopener" style="color:#00d0a0;font-weight:bold">Abrir en Google</a>
       </div>`;
  }
}

function borrarChat(){
  localStorage.removeItem(STORAGE_KEY);
  document.getElementById("chat").innerHTML = "";
}

async function enviar(){
  const input = document.getElementById("txt");
  const texto = input.value.trim();
  if(!texto) return;
  input.value = "";

  addMsg(texto, "user");

  const thinkingEl = renderMsg({ text: "Nova está pensando...", who: "bot" }, false);
  thinkingEl.classList.add("thinking");

  try {
    const r = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: texto })
    });
    const data = await r.json();
    thinkingEl.remove();

    const resp = data.reply || "No encontré una respuesta.";
    addMsg(resp, "bot", data);
    actualizarCine(data);
    hablar(resp);
  } catch (e) {
    thinkingEl.remove();
    const err = "Falló la conexión al consultar.";
    addMsg(err, "bot");
    hablar(err);
  }
}

window.onload = () => {
  const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
  if(saved.length){
    saved.forEach(m => renderMsg(m, false));
  } else {
    renderMsg({ text: "Hola, soy Nova. Hablame o escribime para buscar en YouTube o Google, ver el clima o pedir noticias.", who: "bot" }, false);
  }
  window.scrollTo(0, document.body.scrollHeight);
};
</script>
</body>
</html>
"""


def obtener_clima(ciudad: str = "Formosa") -> str:
    try:
        geo = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": ciudad, "count": 1, "language": "es", "format": "json"},
            timeout=10,
        ).json()
        results = geo.get("results") or []
        if not results:
            return f"No encontré datos de clima para {ciudad}."

        place = results[0]
        lat, lon = place["latitude"], place["longitude"]
        nombre = place.get("name", ciudad)

        weather = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                "timezone": "auto",
            },
            timeout=10,
        ).json()
        cur = weather.get("current") or {}
        return (
            f"En {nombre} hace {cur.get('temperature_2m')}°C, "
            f"humedad del {cur.get('relative_humidity_2m')}% y viento de {cur.get('wind_speed_10m')} km/h."
        )
    except Exception as e:
        print("Error clima:", e)
        return f"No pude obtener el clima de {ciudad} ahora mismo."


def buscar_en_internet(consulta: str) -> str:
    # 1. Si hay GEMINI_API_KEY, responde preguntas, noticias y temas generales
    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    "Sos Nova, un asistente en español claro, directo y natural. "
                                    "Respondé brevemente:\n" + consulta
                                )
                            }
                        ]
                    }
                ]
            }
            r = requests.post(url, json=payload, timeout=20).json()
            candidates = r.get("candidates") or []
            if candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                texto = "".join(p.get("text", "") for p in parts).strip()
                if texto:
                    return texto
        except Exception as e:
            print("Error Gemini:", e)

    # 2. Búsqueda rápida en Wikipedia / DuckDuckGo si no está configurada la clave
    try:
        r = requests.get(
            "https://es.wikipedia.org/api/rest_v1/page/summary/" + quote(consulta),
            timeout=10,
            headers={"User-Agent": "NovaApp/1.0"},
        )
        if r.status_code == 200:
            extract = (r.json().get("extract") or "").strip()
            if extract:
                return extract[:420]
    except Exception:
        pass

    try:
        ddg = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": consulta, "format": "json", "no_html": 1},
            timeout=10,
        ).json()
        abstract = (ddg.get("AbstractText") or "").strip()
        if abstract:
            return abstract[:420]
    except Exception:
        pass

    return f"Busqué '{consulta}' pero no encontré un resumen directo; podés abrir el enlace de Google."


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    msg = (data.get("message") or "").strip()
    low = msg.lower()

    if not msg:
        return jsonify({"reply": "¿Qué necesitás?"})

    # YouTube
    if "youtube" in low:
        query = re.sub(r"\b(busc[aá]|pon[eé]|abr[ií]|en|youtube|de|un|una|video|videos)\b", "", low, flags=re.I)
        query = re.sub(r"\s+", " ", query).strip() or msg
        return jsonify({
            "reply": f"Buscando '{query}' en YouTube.",
            "open_cinema": True,
            "youtube_query": query,
            "youtube_url": f"https://www.youtube.com/results?search_query={quote(query)}",
        })

    # Google
    if "google" in low or low.startswith("buscá ") or low.startswith("busca ") or low.startswith("buscar "):
        query = re.sub(r"\b(busc[aá]|buscar|en|google)\b", "", low, flags=re.I)
        query = re.sub(r"\s+", " ", query).strip() or msg
        return jsonify({
            "reply": f"Buscando '{query}' en Google.",
            "open_cinema": True,
            "google_query": query,
            "google_url": f"https://www.google.com/search?q={quote(query)}",
        })

    # Clima
    if "clima" in low or "temperatura" in low or "tiempo" in low:
        m = re.search(r"(?:en|de)\s+([a-záéíóúñ\s]+)$", low)
        ciudad = m.group(1).strip() if m else "Formosa"
        return jsonify({"reply": obtener_clima(ciudad)})

    # Noticias o preguntas generales ("si no sabe" -> busca en internet)
    respuesta = buscar_en_internet(msg)
    return jsonify({
        "reply": respuesta,
        "google_url": f"https://www.google.com/search?q={quote(msg)}",
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))