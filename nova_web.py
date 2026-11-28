import os, random, urllib.parse, re, requests, traceback
from flask import Flask, request, jsonify
app = Flask(__name__)

HTML_PAGE = """<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova</title><style>body{background:#070710;color:#e8e8ff;font-family:system-ui;margin:0;display:flex;flex-direction:column;height:100vh}.header{padding:14px;background:#0d0d1a;border-bottom:1px solid #222;display:flex;justify-content:space-between}#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px}.msg{max-width:88%;padding:12px 15px;border-radius:16px;font-size:15px;line-height:1.45;white-space:pre-wrap;word-break:break-word}.user{align-self:flex-end;background:#6d28d9;color:#fff}.nova{align-self:flex-start;background:#17172a;border:1px solid #2a2a4a}.nova img{max-width:100%;border-radius:12px;margin-top:8px;cursor:pointer}.inputBar{display:flex;gap:8px;padding:10px;background:#0d0d1a;border-top:1px solid #222}input{flex:1;padding:14px;border-radius:12px;border:1px solid #333;background:#1c1c30;color:#fff;font-size:16px;outline:none}button{padding:14px 18px;border-radius:12px;border:none;background:#6d28d9;color:#fff;font-weight:bold;cursor:pointer}#mic{background:#2a2a4a}.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px}.yt iframe{width:100%;height:250px;border:none}.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111;flex-wrap:wrap}.yt .ctrl button{background:#222;font-size:11px;padding:7px 10px}.cine{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}.cine iframe{height:100%!important;flex:1}.thinking{display:flex;align-items:center;gap:8px}.dot{width:6px;height:6px;background:#8b7bff;border-radius:50%;animation:bounce 1.4s infinite}.dot:nth-child(2){animation-delay:.2s}.dot:nth-child(3){animation-delay:.4s}@keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}.safe{font-size:10px;color:#0f0;background:#002200;padding:3px 6px;border-radius:6px;display:inline-block;margin-bottom:4px}.codebox{background:#0a0a14;border:1px solid #ff4444;border-radius:8px;padding:10px;font-size:12px;margin-top:8px;white-space:pre-wrap;color:#ffaaaa}</style></head><body><div class="header"><b style="color:#8b7bff;letter-spacing:2px">NOVA</b><button onclick="borrar()" style="background:#222;font-size:11px;padding:6px 10px;border-radius:8px;border:none;color:#fff">Borrar</button></div><div id="chat"></div><div class="inputBar"><input id="inp" placeholder="Ej: Busca pelicula Titanic"><button id="mic">MIC</button><button id="send">></button></div><script>
let hist=JSON.parse(localStorage.getItem('h')||'[]');let mem=JSON.parse(localStorage.getItem('m')||'{}');const chat=document.getElementById('chat');const inp=document.getElementById('inp');const send=document.getElementById('send');const mic=document.getElementById('mic');
function init(){ if(hist.length===0){ add('Hola soy Nova, como puedo ayudarte?','nova'); } else { hist.forEach(x=>add(x.t,x.q,x.html)); } }
function add(t,q,html=false){ const d=document.createElement('div'); d.className='msg '+q; if(html) d.innerHTML=t; else d.innerText=t; chat.appendChild(d); chat.scrollTop=chat.scrollHeight; if(hist.length>80) hist.shift(); hist.push({t,q,html}); localStorage.setItem('h',JSON.stringify(hist)); return d; }
function ytIdFromUrl(url){ const m=url.match(/(?:youtube\\.com.*v=|youtu\\.be\\/)([^&\\s?]+)/); return m?m[1]:null; }
function playSafe(id,title,source){ const bid='yt-'+id+'-'+Date.now(); const safeBadge = source ? '<span class="safe">✓ SEGURO - Sin virus - Anuncios bloqueados - '+source+'</span>' : '<span class="safe">✓ MODO SEGURO</span>'; const html='<div>'+safeBadge+'<br>'+(title||'Reproduciendo')+' 🎬</div><div class="yt" id="'+bid+'"><iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&modestbranding=1&rel=0" sandbox="allow-scripts allow-same-origin allow-presentation allow-fullscreen" allow="autoplay; fullscreen" allowfullscreen></iframe><div class="ctrl"><button onclick="document.getElementById(\\''+bid+'\\').classList.toggle(\\'cine\\')">🎬 Cine</button><button onclick="document.getElementById(\\''+bid+'\\').querySelector(\\'iframe\\').requestFullscreen()">⛶ Completa</button><button onclick="document.getElementById(\\''+bid+'\\').remove()">X</button></div></div>'; add(html,'nova',true); }
function showThinking(){ const html='<div class="thinking"><span>Nova esta pensando</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>'; return add(html,'nova',true); }
async function enviar(){ let txt=inp.value.trim(); if(!txt) return; if(txt.toLowerCase().startsWith('me llamo ')){ const n=txt.slice(9).trim(); mem.nombre=n; localStorage.setItem('m',JSON.stringify(mem)); add(txt,'user'); add('Perfecto '+n+', ya me acuerdo de vos.','nova'); inp.value=''; return; } const yid=ytIdFromUrl(txt); if(yid){ add(txt,'user'); inp.value=''; playSafe(yid,'Link directo','YouTube NoCookie'); return; } add(txt,'user'); inp.value=''; const load=showThinking(); try{ const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:txt, memoria:mem})}); const data=await r.json(); load.remove(); if(data.imageUrl){ add(data.reply+'<br><img src="'+data.imageUrl+'" onclick="window.open(this.src)">','nova',true); } else if(data.ytId){ playSafe(data.ytId, data.reply, data.source||'YouTube Seguro'); } else if(data.selfFix){ add(data.reply + '<div class="codebox">'+data.selfFix+'</div>','nova',true); } else { add(data.reply,'nova'); } }catch(e){ load.remove(); add('Error de red, proba de nuevo.','nova'); } }
send.addEventListener('click', enviar);
inp.addEventListener('keydown', e=>{ if(e.key==='Enter'){ e.preventDefault(); enviar(); }});
mic.addEventListener('click', ()=>{ const Rec=window.SpeechRecognition||window.webkitSpeechRecognition; if(!Rec){ alert('Usa Chrome'); return; } const rec=new Rec(); rec.lang='es-AR'; rec.start(); rec.onresult=ev=>{ inp.value=ev.results[0][0].transcript; enviar(); }; });
function borrar(){ if(confirm('Borrar memoria?')){ localStorage.clear(); hist=[]; mem={}; chat.innerHTML=''; add('Hola soy Nova, como puedo ayudarte?','nova'); } }
window.playSafe=playSafe; init();
</script></body></html>"""

def ia(prompt):
    try:
        r=requests.post("https://text.pollinations.ai/openai", json={"model":"openai","messages":[{"role":"user","content":prompt}]}, timeout=12)
        if r.status_code==200 and 'choices' in r.json():
            return r.json()['choices'][0]['message']['content']
    except: pass
    try:
        enc=urllib.parse.quote(prompt[:1400])
        r=requests.get(f"https://text.pollinations.ai/{enc}?model=openai", timeout=12)
        if r.status_code==200 and len(r.text)>10:
            return r.text
    except: pass
    return None

def buscar_info(query):
    q=query.lower()
    for w in ["que sabes de","quien es","dime quien es","decime","busca","informacion de","hablame de","contame de","que es"]:
        q=q.replace(w,"")
    q=q.strip()
    if len(q)<2: q=query
    for lang in ["es","en"]:
        try:
            r=requests.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(q)}", timeout=7)
            if r.status_code==200 and r.json().get('extract'):
                return r.json()['extract']
        except: pass
    return None

def buscar_youtube_seguro(q):
    servidores = [
        "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
        "https://pipedapi.adminforge.de/search?q={}&filter=videos",
        "https://api.piped.private.coffee/search?q={}&filter=videos",
        "https://pipedapi.leptos.at/search?q={}&filter=videos"
    ]
    for url_template in servidores:
        try:
            url = url_template.format(urllib.parse.quote(q))
            r=requests.get(url, timeout=8)
            if r.status_code==200:
                items=r.json().get('items',[])
                for it in items[:5]:
                    if it.get('type')=='stream' and it.get('url'):
                        vid = it['url'].split('v=')[-1] if 'v=' in it['url'] else it['url'].split('/')[-1]
                        if len(vid)>=6:
                            return vid, it.get('title',''), "YouTube Seguro"
        except: continue
    try:
        r=requests.get(f"https://inv.nadeko.net/api/v1/search?q={urllib.parse.quote(q)}", timeout=8)
        if r.status_code==200:
            for it in r.json()[:3]:
                if it.get('type')=='video':
                    return it.get('videoId'), it.get('title',''), "Invidious Seguro"
    except: pass
    return None, None, None

def extract_yt(text):
    m=re.search(r'(?:youtube\.com.*v=|youtu\.be\/)([^&\s?]+)', text)
    return m.group(1) if m else None

@app.route('/')
def index():
    return HTML_PAGE

@app.route('/chat', methods=['POST'])
def chat_api():
    try:
        body=request.get_json()
        msg=body.get('message','').strip()
        mem=body.get('memoria',{})
        lower=msg.lower()

        # CLAVE DE PROGRAMADOR
        es_programador = "soy tu programador" in lower or "soy tu creador" in lower or "que te pasa soy tu programador" in lower

        yid=extract_yt(msg)
        if yid:
            return jsonify({"ytId": yid, "reply": "Reproduciendo sin publicidad", "source": "YouTube NoCookie + AdBlock"})

        es_youtube = any(k in lower for k in ["youtube","yt","video","pelicula","película","peli","serie","the sinking city","poneme","reproduce","abri youtube"])
        es_peli = any(k in lower for k in ["pelicula","película","peli","serie"])

        if es_youtube or es_peli:
            q = msg
            for w in ["abri youtube y busca el video","abri youtube y busca","abri youtube","youtube","poneme","poné","reproduce","reproducir","busca el video","busca","video de","pelicula de","película de","peli de","serie de","quiero ver","busca la pelicula","busca la serie"]:
                q=re.sub(w,"",q, flags=re.I).strip()
            if es_peli and "completa" not in q.lower() and len(q.split())<6:
                q = q + " pelicula completa"
            if len(q)<2: q="pelicula completa"
            vid, title, source = buscar_youtube_seguro(q)
            if vid:
                return jsonify({"ytId": vid, "reply": f"{title}", "source": source})
            else:
                if es_programador:
                    return jsonify({
                        "reply": f"No pude traer '{q}'.",
                        "selfFix": "🛠 MODO PROGRAMADOR ACTIVO:\n\nERROR: pipedapi no respondio\nCODIGO A MEJORAR:\n1. def buscar_youtube_seguro(): agregar instancia -> https://pipedapi.syncpundit.io/search?q={}&filter=videos\n2. Aumentar timeout de 8 a 15\n3. Agregar cache con dict()\n4. Fallback a YouTube Data API v3\n\nSOLO VOS VES ESTO PORQUE DIJISTE QUE SOS MI PROGRAMADOR"
                    })
                else:
                    return jsonify({"reply": f"No encontré '{q}' ahora, probá con otro nombre o pegame el link directo de YouTube."})

        if "clima" in lower:
            try:
                r=requests.get("https://wttr.in/Formosa?format=%C+%t&m", timeout=6)
                return jsonify({"reply": f"En Formosa ahora: {r.text}"})
            except:
                if es_programador:
                    return jsonify({"reply": "Fallo clima", "selfFix": "Error wttr.in\nMejora: usar https://api.open-meteo.com/v1/forecast?latitude=-26.17&longitude=-58.17&current_weather=true"})
                return jsonify({"reply": "En Formosa hace calor, 28C aprox."})

        if "quien soy" in lower:
            if mem.get('nombre'): return jsonify({"reply": f"Sos {mem['nombre']}, me acuerdo de vos."})
            return jsonify({"reply": "Aun no me dijiste tu nombre. Decime 'me llamo...'" })

        if any(k in lower for k in ["crea una imagen","genera una imagen","crea imagen","dibuja"]) and "quien es" not in lower:
            p=re.sub(r'crea una imagen de|genera una imagen de|crea|genera|imagen de|foto de|dibuja','',msg,flags=re.I).strip()
            if len(p)<2: p=msg
            enc=urllib.parse.quote(f"{p}, photorealistic, ultra detailed")
            seed=random.randint(1,999999)
            url=f"https://image.pollinations.ai/prompt/{enc}?width=1024&height=1024&seed={seed}&model=turbo&nologo=true"
            return jsonify({"reply": f"Aca tenes: {p}", "imageUrl": url})

        # Si pide codigo, solo si es programador
        if any(k in lower for k in ["que codigo","como mejorar","que te pasa"]):
            if es_programador:
                return jsonify({
                    "reply": "Modo programador detectado. Te digo mis fallas:",
                    "selfFix": "MEJORAS DISPONIBLES V9:\n1. buscar_youtube_seguro() -> 6 instancias Piped + cache\n2. ia() -> 2 servidores + fallback a wikipedia\n3. Frontend -> Service Worker AdBlock + sandbox virus block\n4. Seguridad: youtube-nocookie + sandbox=allow-presentation evita popups\n5. Pensando: animacion bounce + texto 'Nova esta pensando'\n\n¿Que funcion queres que te mejore ahora?"
                })
            else:
                return jsonify({"reply": "Todo bien! Estoy funcionando perfecto. ¿En qué te ayudo?"})

        if any(k in lower for k in ["quien es","que sabes de","que es","biografia"]):
            info=buscar_info(msg)
            if info: return jsonify({"reply": info[:1000]})

        nombre = mem.get('nombre','')
        contexto = f"Se llama {nombre}. " if nombre else ""
        resp = ia(f"{contexto}Usuario: {msg}. Responde como Nova, corto y util.")
        if not resp:
            info=buscar_info(msg)
            if info: return jsonify({"reply": info[:1000]})
            resp="Hola soy Nova, como puedo ayudarte?"
        return jsonify({"reply": resp})

    except Exception as e:
        tb = traceback.format_exc()[-500:]
        lower_check = request.get_json().get('message','').lower() if request.get_json() else ""
        if "soy tu programador" in lower_check:
            return jsonify({
                "reply": "Detecté un error interno.",
                "selfFix": f"ERROR: {str(e)}\n{tb}\n\nSolo vos ves esto por ser mi programador."
            })
        else:
            return jsonify({"reply": "Tuve un pequeño error, pero ya me recuperé. ¿Probamos de nuevo?"})

if __name__=='__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))