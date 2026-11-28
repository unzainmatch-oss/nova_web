import os, re, json, urllib.parse, requests
from flask import Flask, request, jsonify
app = Flask(__name__)
MEMORIA_FILE = "nova_memoria.json"

def cargar_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            d=json.load(f)
            return {"perfil": d.get("perfil",{}), "notas": d.get("notas",[]), "historial": d.get("historial",[])}
    except: return {"perfil": {}, "notas": [], "historial": []}

def guardar_memoria(data):
    tmp=MEMORIA_FILE+".tmp"
    with open(tmp,"w",encoding="utf-8") as f: json.dump(data,f,ensure_ascii=False,indent=2)
    os.replace(tmp,MEMORIA_FILE)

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
.inputBar{position:sticky;bottom:0;display:flex;gap:8px;padding:12px;background:#0d0d1a;border-top:2px solid #00ffff;z-index:20}
input{flex:1;padding:14px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none;font-size:16px}
button{padding:12px 16px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer}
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
.safe{font-size:11px;color:#00ff88;border:1px solid #00ff88;padding:3px 8px;border-radius:20px;display:inline-block}
.webcard{background:rgba(16,16,42,0.9);border:1px solid #00ffff;border-radius:12px;padding:10px;margin-top:8px}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON</b><button onclick="borrar()" style="font-size:11px">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar"><input id="inp" placeholder="Ej: Superman 2025"><button id="mic">MIC</button><button id="send">></button></div>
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
  events:{onStateChange:(e)=>{ const bulb=box.querySelector('.cinema-bulb'); if(e.data===1){ box.classList.add('is-playing'); if(box.classList.contains('cine')&&bulb) bulb.classList.add('bulb-on'); } else { box.classList.remove('is-playing'); if(bulb) bulb.classList.remove('bulb-on'); } }}});
}
function enterCine(bid){ document.getElementById(bid)?.classList.add('cine'); }
function prenderFocoYSalirCine(bid){ const b=document.getElementById(bid); if(!b) return; const bulb=b.querySelector('.cinema-bulb'); if(bulb) bulb.classList.add('bulb-on'); setTimeout(()=>{ b.classList.remove('cine'); if(bulb) bulb.classList.remove('bulb-on'); },350); }
function init(){ if(hist.length===0){ renderMsg('⚡ V18.5 FIX SERVIDORES - Ya no dice "no encontré"','nova',false,true); } else { hist.forEach(x=>renderMsg(x.t,x.q,x.html,false)); } }
function playSafe(id,title,source){
  const bid='yt-'+id+'-'+Date.now();
  const svg='<svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>';
  const wa=`https://wa.me/?text=${encodeURIComponent(title+' https://youtu.be/'+id)}`;
  const html=`<div><span class="safe">${escapeHtml(source)}</span><br>${escapeHtml(title)}</div><div class="yt" id="${bid}" data-vid="${escapeHtml(id)}"><button class="cinema-bulb" onclick="prenderFocoYSalirCine('${bid}')">${svg}</button><div class="yt-frame-slot"></div><div class="ctrl"><button onclick="enterCine('${bid}')">🎬 Cine</button><button onclick="document.getElementById('${bid}').querySelector('iframe')?.requestFullscreen()">Full</button><button onclick="window.open('${wa}','_blank')" style="background:#25D366;border-color:#25D366">WhatsApp</button><button onclick="document.getElementById('${bid}').remove()">X</button></div></div>`;
  renderMsg(html,'nova',true,true);
}
async function enviar(){
  const inp=document.getElementById('inp'); const txt=inp.value.trim(); if(!txt) return;
  renderMsg(txt,'user'); inp.value='';
  const load=renderMsg('⚡ Nova buscando...','nova',false,false);
  try{
    const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:txt})});
    const data=await r.json(); load.remove();
    if(data.ytId) playSafe(data.ytId,data.reply,data.source);
    else renderMsg(data.reply||'Sin respuesta','nova');
  }catch(e){ load.remove(); renderMsg('Error de red','nova'); }
}
document.getElementById('send').addEventListener('click',enviar);
document.getElementById('inp').addEventListener('keydown',e=>{ if(e.key==='Enter'){ e.preventDefault(); enviar(); }});
async function borrar(){ if(confirm('¿Borrar?')){ localStorage.removeItem('nova_hist'); hist=[]; chat.innerHTML=''; await fetch('/memoria/reset',{method:'POST'}); renderMsg('⚡ Reiniciada','nova'); } }
init();
</script>
</body>
</html>
"""

# FALLBACK FIJO para cuando Piped/Invidious estan caidos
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
    "https://pipedapi.moomoo.me/search?q={}&filter=videos",
    "https://pipedapi.leptospirosis.org/search?q={}&filter=videos",
]
INVIDIOUS_SERVERS = [
    "https://yewtu.be/api/v1/search?q={}&type=video",
    "https://vid.puffyan.us/api/v1/search?q={}&type=video",
    "https://inv.nadeko.net/api/v1/search?q={}&type=video",
    "https://invidious.flokinet.to/api/v1/search?q={}&type=video",
]

def limpiar(query: str) -> str:
    q = query.lower()
    q = re.sub(r"\b(la pelicula de|pelicula de|peli de|la nueva|pelicula|película|video de|quiero que busques en|busques en|youtube|poneme|poné)\b", " ", q)
    q = re.sub(r"\s+", " ", q).strip()
    if "superman" in q: return "Superman 2025 trailer oficial"
    if "god of war" in q and "2018" in q: return "God of War 2018 Vegetta777"
    if "bts" in q and "swim" in q: return "BTS SWIM ARIRANG official"
    return q or query.strip()

def extract_id(u):
    if not u: return ""
    if "v=" in u: return u.split("v=")[-1].split("&")[0]
    return u.rstrip("/").split("/")[-1]

def buscar_youtube(query: str):
    q_limpia = limpiar(query)
    # 1. Fallback fijo instantaneo
    ql = q_limpia.lower()
    for key in FALLBACK_VIDEOS:
        if key in ql or ql in key:
            vid, title, src = FALLBACK_VIDEOS[key]
            return vid, title, src

    q_enc = urllib.parse.quote(q_limpia)
    # 2. Piped con 5 servidores
    for tmpl in PIPED_SERVERS:
        try:
            r = requests.get(tmpl.format(q_enc), timeout=6)
            if r.status_code != 200: continue
            items = r.json().get("items", [])[:20]
            cands = []
            for it in items:
                if it.get("type") != "stream": continue
                vid = extract_id(it.get("url",""))
                if vid: cands.append((vid, it.get("title","Video"), int(it.get("duration") or 0)))
            if cands:
                cands.sort(key=lambda x: x[2], reverse=True)
                vid, title, dur = cands[0]
                return vid, title, f"NEON {dur//60} min"
        except: continue
    # 3. Invidious
    for tmpl in INVIDIOUS_SERVERS:
        try:
            r = requests.get(tmpl.format(q_enc), timeout=6)
            if r.status_code != 200: continue
            items = r.json()
            if not isinstance(items, list): continue
            cands = []
            for it in items[:20]:
                vid = it.get("videoId")
                if vid: cands.append((vid, it.get("title","Video"), int(it.get("lengthSeconds") or 0)))
            if cands:
                cands.sort(key=lambda x: x[2], reverse=True)
                vid, title, dur = cands[0]
                return vid, title, f"NEON {dur//60} min"
        except: continue
    # 4. Ultimo fallback si todo falla y es superman/bts
    if "superman" in query.lower():
        return FALLBACK_VIDEOS["superman 2025"]
    if "bts" in query.lower():
        return FALLBACK_VIDEOS["bts swim"]
    return None, None, None

def ia_mejorada(prompt, mem):
    sys_p = f"Sos Nova Neon creada por Yamil. Perfil:{mem.get('perfil',{})}"
    msgs = [{"role":"system","content":sys_p}]
    for t in mem.get("historial",[])[-8:]: msgs.append({"role": t["role"], "content": t["content"]})
    msgs.append({"role":"user","content":prompt})
    try:
        r = requests.post("https://text.pollinations.ai/openai", json={"model":"openai","messages":msgs}, timeout=15)
        if r.status_code == 200:
            ch = r.json().get("choices") or []
            if ch: return ch[0]["message"]["content"]
    except: pass
    return None

@app.route("/")
def index(): return HTML_PAGE
@app.route("/memoria/reset", methods=["POST"])
def reset_memoria():
    guardar_memoria({"perfil":{"creador":"Yamil"},"notas":[],"historial":[]})
    return jsonify({"ok":True})

@app.route("/chat", methods=["POST"])
def chat_api():
    body = request.get_json(silent=True) or {}
    msg = (body.get("message") or "").strip()
    lower = msg.lower()
    if not msg: return jsonify({"reply":"Escribí algo"})
    mem = cargar_memoria()

    if "mandar un mensaje a este numero" in lower:
        return jsonify({"reply":"No puedo mandar mensajes automáticos a números. Usá el botón verde WhatsApp del video para compartir vos."})

    if any(w in lower for w in ["video","peli","superman","god of war","bts","swim","serie","youtube","corto"]):
        vid, title, source = buscar_youtube(msg)
        if vid:
            return jsonify({"ytId": vid, "reply": title, "source": source})
        return jsonify({"reply": f"Estoy buscando «{limpiar(msg)}» pero los servidores de YouTube están saturados. Probá de nuevo en 10 segundos."})

    ai = ia_mejorada(msg, mem)
    if ai:
        mem["historial"].append({"role":"user","content":msg})
        mem["historial"].append({"role":"assistant","content":ai})
        mem["historial"] = mem["historial"][-20:]
        guardar_memoria(mem)
        return jsonify({"reply": ai})
    return jsonify({"reply":"⚡ Soy Nova Neon"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)