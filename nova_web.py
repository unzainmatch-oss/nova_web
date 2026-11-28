import os
import json
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
MEMORIA_FILE = "nova_memoria.json"


def cargar_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            return {
                "perfil": d.get("perfil", {}),
                "notas": d.get("notas", []),
                "historial": d.get("historial", []),
            }
    except Exception:
        return {"perfil": {}, "notas": [], "historial": []}


def guardar_memoria(data):
    tmp = MEMORIA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MEMORIA_FILE)


HTML_PAGE = """
<!DOCTYPE html><html lang="es"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Nova Neon</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{background:#050510;color:#e8e8ff;font-family:system-ui;display:flex;flex-direction:column;overflow:hidden}
.header{padding:12px 16px;background:rgba(13,13,26,0.98);border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;align-items:center;box-shadow:0 0 20px #8b5cf6;z-index:10;flex-shrink:0}
.header b{font-family:'Orbitron';letter-spacing:4px;color:#fff;text-shadow:0 0 10px #8b5cf6,0 0 20px #00ffff;font-size:18px}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px;padding-bottom:20px}
.msg{max-width:92%;padding:12px 15px;border-radius:16px;font-size:15px;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6);color:#fff}
.nova{align-self:flex-start;background:rgba(23,23,42,0.92);border:1px solid #8b5cf6}
.inputBar{position:sticky;bottom:0;left:0;right:0;display:flex;gap:8px;padding:12px;padding-bottom:calc(12px + env(safe-area-inset-bottom));background:rgba(13,13,26,1);border-top:2px solid #00ffff;box-shadow:0 -5px 20px rgba(0,255,255,0.3);z-index:20;flex-shrink:0}
input{flex:1;padding:14px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none;font-size:16px}
button{padding:12px 16px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#1e293b;border-color:#00ffff}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff;position:relative}
.yt iframe,.yt .yt-frame-slot{width:100%;height:240px;border:none;display:block}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111}
.cine{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe,.cine .yt-frame-slot{height:100%!important;flex:1}
.cine .ctrl{display:none}
.cinema-bulb{display:none;position:fixed;top:20px;right:20px;z-index:10002;width:56px;height:56px;border-radius:50%;border:2px solid #475569;background:rgba(15,23,42,0.9);color:#64748b;align-items:center;justify-content:center;cursor:pointer}
.cine .cinema-bulb{display:flex!important}
.cinema-bulb.bulb-on{background:radial-gradient(circle,#fef08a 0%,#f59e0b 85%);border-color:#fef9c3;color:#78350f;box-shadow:0 0 30px #facc15}
.cinema-bulb svg{width:28px;height:28px;fill:currentColor}
.thinking{display:flex;align-items:center;gap:8px;color:#00ffff}
.dot{width:7px;height:7px;background:#00ffff;border-radius:50%;animation:bounce 1.4s infinite}
@keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
.safe{font-size:11px;color:#00ff88;background:rgba(0,255,136,0.1);padding:3px 8px;border-radius:20px;border:1px solid #00ff88;display:inline-block;margin-bottom:4px}
.webcard{background:rgba(16,16,42,0.9);border:1px solid #00ffff;border-radius:12px;padding:10px;margin-top:8px}
.webcard a{color:#00ffff;display:inline-block;margin-top:4px}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON</b><button onclick="borrar()" style="font-size:11px;padding:6px 10px;">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar"><input id="inp" placeholder="Ej: Los Vengadores 2012 completa"><button id="mic">MIC</button><button id="send">></button></div>
<script src="https://www.youtube.com/iframe_api"></script>
<script>
let hist=JSON.parse(localStorage.getItem('nova_hist')||'[]');
let ytReady=false; const ytPlayers={}; const chat=document.getElementById('chat');
function onYouTubeIframeAPIReady(){ ytReady=true; document.querySelectorAll('.yt[data-vid]').forEach(b=>initPlayerForBox(b)); }
function escapeHtml(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function renderMsg(t,q,html=false,save=true){
  const d=document.createElement('div'); d.className='msg '+q;
  if(html) d.innerHTML=t; else d.textContent=t;
  chat.appendChild(d); chat.scrollTop=chat.scrollHeight;
  if(save){ hist.push({t,q,html}); localStorage.setItem('nova_hist',JSON.stringify(hist)); }
  if(html){ d.querySelectorAll('.yt[data-vid]').forEach(b=>initPlayerForBox(b)); }
  return d;
}
function initPlayerForBox(box){
  if(!ytReady||box.dataset.initialized==='1') return;
  const vid=box.dataset.vid; const slot=box.querySelector('.yt-frame-slot');
  if(!vid||!slot) return; box.dataset.initialized='1';
  const pid='player-'+box.id; slot.id=pid;
  ytPlayers[box.id]=new YT.Player(pid,{videoId:vid,host:'https://www.youtube-nocookie.com',playerVars:{autoplay:1,rel:0,modestbranding:1,playsinline:1},
  events:{onStateChange:(e)=>{ const bulb=box.querySelector('.cinema-bulb'); if(e.data===YT.PlayerState.PLAYING){ box.classList.add('is-playing'); if(box.classList.contains('cine')&&bulb) bulb.classList.add('bulb-on'); } else { box.classList.remove('is-playing'); if(bulb) bulb.classList.remove('bulb-on'); } }}});
}
function enterCine(bid){ const box=document.getElementById(bid); if(!box) return; box.classList.add('cine'); }
function prenderFocoYSalirCine(bid){ const box=document.getElementById(bid); if(!box) return; const bulb=box.querySelector('.cinema-bulb'); if(bulb) bulb.classList.add('bulb-on'); setTimeout(()=>{ box.classList.remove('cine'); box.classList.remove('is-playing'); if(bulb) bulb.classList.remove('bulb-on'); },350); }
function init(){ if(hist.length===0){ renderMsg('⚡ Hola soy Nova Neon. Decí peli o serie y te busco video o dónde ver.','nova',false,true); } else { hist.forEach(x=>renderMsg(x.t,x.q,x.html,false)); } }
function playSafe(id,title,source,legalLink){
  const bid='yt-'+id+'-'+Date.now();
  const bulbSvg='<svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>';
  const html=`<div><span class="safe">✓ ${escapeHtml(source)}</span><br>${escapeHtml(title)}</div><div class="yt" id="${bid}" data-vid="${escapeHtml(id)}"><button class="cinema-bulb" onclick="prenderFocoYSalirCine('${bid}')">${bulbSvg}</button><div class="yt-frame-slot"></div><div class="ctrl"><button onclick="enterCine('${bid}')">🎬 Cine</button><button onclick="document.getElementById('${bid}').querySelector('iframe')?.requestFullscreen()">Full</button><button onclick="document.getElementById('${bid}').remove()">X</button></div></div>${legalLink||''}`;
  renderMsg(html,'nova',true,true);
}
function showThinking(){ return renderMsg('<div class="thinking"><span>⚡ Nova pensando</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>','nova',true,false); }
async function enviar(){
  const inp=document.getElementById('inp'); const txt=inp.value.trim(); if(!txt) return;
  renderMsg(txt,'user'); inp.value=''; const load=showThinking();
  try{
    const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:txt})});
    const data=await r.json(); load.remove();
    if(data.ytId){ playSafe(data.ytId, data.reply, data.source, data.legalHtml); }
    else if(data.progHtml){ renderMsg((data.reply||'')+data.progHtml,'nova',true,true); }
    else { renderMsg(data.reply||'Sin respuesta.','nova'); }
  }catch(e){ load.remove(); renderMsg('Error de red','nova'); }
}
document.getElementById('send').addEventListener('click',enviar);
document.getElementById('inp').addEventListener('keydown',e=>{ if(e.key==='Enter'){ e.preventDefault(); enviar(); }});
document.getElementById('mic').addEventListener('click',()=>{
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Rec){ alert('Usá Chrome'); return; }
  const rec=new Rec(); rec.lang='es-AR'; rec.start();
  rec.onresult=ev=>{ document.getElementById('inp').value=ev.results[0][0].transcript; enviar(); };
});
async function borrar(){
  if(confirm('¿Borrar?')){ localStorage.removeItem('nova_hist'); hist=[]; chat.innerHTML=''; await fetch('/memoria/reset',{method:'POST'}); renderMsg('⚡ Reiniciada.','nova'); }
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
                return best_id, best_title, f"NEON {best_dur // 60} min"
        except Exception:
            continue
    return None, None, None


def ia_mejorada(prompt: str, mem: dict):
    system_prompt = (
        f"Sos Nova Neon creada por Yamil. Perfil: {mem.get('perfil', {})}. "
        f"Notas: {mem.get('notas', [])}. Razonamiento paso a paso, español argentino."
    )
    mensajes = [{"role": "system", "content": system_prompt}]
    for turno in mem.get("historial", [])[-8:]:
        mensajes.append({"role": turno["role"], "content": turno["content"]})
    mensajes.append({"role": "user", "content": prompt})
    try:
        resp = requests.post(
            "https://text.pollinations.ai/openai",
            json={"model": "openai", "messages": mensajes},
            timeout=15,
        )
        if resp.status_code == 200:
            choices = resp.json().get("choices") or []
            if choices:
                return choices[0]["message"]["content"]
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
    lower = msg.lower()
    if not msg:
        return jsonify({"reply": "Escribí algo."})

    mem = cargar_memoria()
    es_yamil = "yamil" in lower
    es_programador = "soy tu programador" in lower or "soy tu creador" in lower or es_yamil
    es_creador_total = es_yamil or es_programador

    if es_creador_total and any(
        k in lower
        for k in ["escribir todo tu codigo", "dame todo tu codigo", "codigo mejorado", "muestra tu codigo"]
    ):
        return jsonify({
            "reply": "⚡ Yamil acceso ok. Este código ya tiene el fix.",
            "progHtml": "<div class='webcard'>Header solo NOVA NEON + Input fix sticky + Foco fix + Enlaces actualizados</div>",
        })

    if any(
        w in lower
        for w in [
            "video", "peli", "pelicula", "película", "poner ", "reproducir",
            "youtube", "terror", "coreana", "spider", "vengadores", "avengers", "serie"
        ]
    ):
        solo_largas = any(
            w in lower for w in ["2 horas", "dos horas", "larga", "completa", "pelicula", "película", "serie"]
        )
        vid, title, source = buscar_youtube_largo(msg, solo_largas=solo_largas)
        q_enc = urllib.parse.quote(msg)
        msg_seguro = msg.replace("<", "&lt;").replace(">", "&gt;")

        legal_html = (
            f'<div class="webcard">🎬 <b>{msg_seguro}</b><br>'
            f'Opciones de búsqueda:<br>'
            f'<a href="https://www.cinecalidad.ec/?s={q_enc}" target="_blank" rel="noopener noreferrer">Ver en Cinecalidad</a><br>'
            f'<a href="https://cuevana3v.pro/?s={q_enc}" target="_blank" rel="noopener noreferrer">Ver en Cuevana</a></div>'
        )

        if vid:
            return jsonify({
                "ytId": vid,
                "reply": title,
                "source": source,
                "legalHtml": legal_html,
            })
        return jsonify({
            "reply": f"No encontré video largo de {msg}.",
            "progHtml": legal_html,
        })

    ai_reply = ia_mejorada(msg, mem)
    if ai_reply:
        mem["historial"].append({"role": "user", "content": msg})
        mem["historial"].append({"role": "assistant", "content": ai_reply})
        mem["historial"] = mem["historial"][-20:]
        guardar_memoria(mem)
        return jsonify({"reply": ai_reply})

    return jsonify({"reply": "⚡ Soy Nova Neon"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)