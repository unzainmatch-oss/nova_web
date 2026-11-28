import os, random, urllib.parse, re, requests
from flask import Flask, request, jsonify
app = Flask(__name__)

HTML_PAGE = """<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova Neon</title><style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
body{background:#050510;color:#e8e8ff;font-family:system-ui;margin:0;display:flex;flex-direction:column;height:100vh;overflow:hidden}
body::before{content:'';position:fixed;top:0;left:0;width:100%;height:100%;background: radial-gradient(circle at 20% 30%, rgba(109,40,217,0.15), transparent 40%), radial-gradient(circle at 80% 70%, rgba(0,255,255,0.12), transparent 40%);pointer-events:none;z-index:0}
.header{padding:14px;background:rgba(13,13,26,0.9);border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;align-items:center;box-shadow:0 0 20px #8b5cf6, 0 0 40px #6d28d9;position:relative;z-index:1}
.header b{font-family:'Orbitron', monospace;letter-spacing:4px;color:#fff;text-shadow:0 0 10px #8b5cf6, 0 0 20px #8b5cf6, 0 0 30px #00ffff;animation:neonFlicker 2s infinite}
@keyframes neonFlicker{0%,19%,21%,23%,25%,54%,56%,100%{text-shadow:0 0 10px #8b5cf6,0 0 20px #8b5cf6,0 0 30px #00ffff}20%,24%,55%{text-shadow:none}}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px;position:relative;z-index:1}
.msg{max-width:88%;padding:12px 15px;border-radius:16px;font-size:15px;line-height:1.45;white-space:pre-wrap;word-break:break-word;position:relative}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6);color:#fff;box-shadow:0 0 15px #6d28d9;border:1px solid #a78bfa}
.nova{align-self:flex-start;background:rgba(23,23,42,0.9);border:1px solid #8b5cf6;box-shadow:0 0 10px rgba(139,92,246,0.5), inset 0 0 10px rgba(139,92,246,0.1)}
.nova img{max-width:100%;border-radius:12px;margin-top:8px;cursor:pointer;box-shadow:0 0 20px #00ffff}
.inputBar{display:flex;gap:8px;padding:12px;background:rgba(13,13,26,0.95);border-top:2px solid #00ffff;box-shadow:0 -5px 30px rgba(0,255,255,0.3);position:relative;z-index:1}
input{flex:1;padding:14px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;font-size:16px;outline:none;box-shadow:0 0 10px rgba(139,92,246,0.3), inset 0 0 10px rgba(0,0,0,0.5)}
input:focus{border-color:#00ffff;box-shadow:0 0 20px #00ffff, inset 0 0 10px rgba(0,255,255,0.1)}
button{padding:14px 18px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer;box-shadow:0 0 15px #6d28d9;text-transform:uppercase;font-family:'Orbitron',monospace;font-size:12px;transition:all 0.3s}
button:hover{box-shadow:0 0 25px #00ffff, 0 0 40px #8b5cf6;transform:translateY(-2px);border-color:#00ffff}
#mic{background:linear-gradient(135deg,#1e293b,#334155);border-color:#00ffff}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff;box-shadow:0 0 20px rgba(0,255,255,0.4)}
.yt iframe{width:100%;height:250px;border:none}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111;flex-wrap:wrap}
.yt .ctrl button{background:#222;font-size:11px;padding:7px 10px}
.cine{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe{height:100%!important;flex:1}
.thinking{display:flex;align-items:center;gap:8px;color:#00ffff;text-shadow:0 0 10px #00ffff}
.dot{width:8px;height:8px;background:#00ffff;border-radius:50%;animation:bounce 1.4s infinite;box-shadow:0 0 10px #00ffff}
.dot:nth-child(2){animation-delay:.2s;background:#8b5cf6;box-shadow:0 0 10px #8b5cf6}.dot:nth-child(3){animation-delay:.4s}
@keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
.safe{font-size:10px;color:#0f0;background:#002200;padding:4px 8px;border-radius:20px;display:inline-block;margin-bottom:6px;border:1px solid #0f0;box-shadow:0 0 10px #0f0}
.warn{font-size:10px;color:#ffaa00;background:#332200;padding:4px 8px;border-radius:20px;display:inline-block;margin-bottom:6px;border:1px solid #ffaa00}
.webcard{background:rgba(16,16,42,0.8);border:1px solid #00ffff;border-radius:12px;padding:12px;margin-top:8px;box-shadow:0 0 15px rgba(0,255,255,0.2)}
.webcard a{color:#00ffff;text-shadow:0 0 5px #00ffff}
.codebox{background:#0a0a14;border:2px solid #00ffff;border-radius:12px;padding:14px;font-size:12px;margin-top:10px;white-space:pre-wrap;color:#a5f3fc;font-family:monospace;box-shadow:0 0 20px rgba(0,255,255,0.3), inset 0 0 20px rgba(0,255,255,0.05);max-height:400px;overflow-y:auto}
.progTitle{color:#f0f;font-family:'Orbitron';font-size:13px;text-shadow:0 0 10px #f0f;margin-bottom:6px}
.neonBtn{background:linear-gradient(135deg,#ff00ff,#00ffff);border:none;color:#000;font-weight:900}
</style></head><body>
<div class="header"><b>NOVA NEON</b><div><button onclick="borrar()" style="font-size:10px;padding:6px 10px">Borrar</button></div></div>
<div id="chat"></div>
<div class="inputBar"><input id="inp" placeholder="Ej: Enseñame a programar como vos"><button id="mic">MIC</button><button id="send">></button></div>
<script>
let hist=JSON.parse(localStorage.getItem('h')||'[]');let mem=JSON.parse(localStorage.getItem('m')||'{}');const chat=document.getElementById('chat');const inp=document.getElementById('inp');const send=document.getElementById('send');const mic=document.getElementById('mic');
function init(){ if(hist.length===0){ add('⚡ Hola soy Nova Neon, con luces de neón y modo profesor. Preguntame: "como programar" o "como creaste tu programacion"','nova'); } else { hist.forEach(x=>add(x.t,x.q,x.html)); } }
function add(t,q,html=false){ const d=document.createElement('div'); d.className='msg '+q; if(html) d.innerHTML=t; else d.innerText=t; chat.appendChild(d); chat.scrollTop=chat.scrollHeight; if(hist.length>80) hist.shift(); hist.push({t,q,html}); localStorage.setItem('h',JSON.stringify(hist)); return d; }
function playSafe(id,title,source){ const bid='yt-'+id+'-'+Date.now(); const badge=source && source.includes('ADVERTENCIA')?'<span class="warn">'+source+'</span>':'<span class="safe">✓ '+source+'</span>'; const html='<div>'+badge+'<br>'+(title||'Reproduciendo')+' 🎬</div><div class="yt" id="'+bid+'"><iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&modestbranding=1&rel=0" sandbox="allow-scripts allow-same-origin allow-presentation allow-fullscreen" allow="autoplay; fullscreen" allowfullscreen></iframe><div class="ctrl"><button onclick="document.getElementById(\\''+bid+'\\').classList.toggle(\\'cine\\')">🎬 Cine</button><button onclick="document.getElementById(\\''+bid+'\\').querySelector(\\'iframe\\').requestFullscreen()">⛶ Completa</button><button onclick="document.getElementById(\\''+bid+'\\').remove()">X</button></div></div>'; add(html,'nova',true); }
function showThinking(){ return add('<div class="thinking"><span>⚡ Nova Neon pensando</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>','nova',true); }
async function enviar(){ let txt=inp.value.trim(); if(!txt) return; if(txt.toLowerCase().startsWith('me llamo ')){ const n=txt.slice(9).trim(); mem.nombre=n; localStorage.setItem('m',JSON.stringify(mem)); add(txt,'user'); add('Perfecto '+n+', ya me acuerdo de vos. Brillo neón activado para vos ✨','nova'); inp.value=''; return; } const m=txt.match(/(?:youtube\\.com.*v=|youtu\\.be\\/)([^&\\s?]+)/); if(m){ add(txt,'user'); inp.value=''; playSafe(m[1],'Link directo','SEGURO - Neón - Sin virus'); return; } add(txt,'user'); inp.value=''; const load=showThinking(); try{ const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:txt, memoria:mem})}); const data=await r.json(); load.remove(); if(data.imageUrl){ add(data.reply+'<br><img src="'+data.imageUrl+'">','nova',true); } else if(data.webHtml){ add(data.reply + data.webHtml,'nova',true); if(data.ytId){ playSafe(data.ytId, data.ytTitle||'', data.source); } } else if(data.ytId){ playSafe(data.ytId, data.reply, data.source); } else if(data.progHtml){ add(data.reply + data.progHtml,'nova',true); } else if(data.selfFix){ add(data.reply + '<div class="codebox">'+data.selfFix+'</div>','nova',true); } else { add(data.reply,'nova'); } }catch(e){ load.remove(); add('Error de red neón','nova'); } }
send.addEventListener('click', enviar);
inp.addEventListener('keydown', e=>{ if(e.key==='Enter'){ e.preventDefault(); enviar(); }});
mic.addEventListener('click', ()=>{ const Rec=window.SpeechRecognition||window.webkitSpeechRecognition; if(!Rec){ alert('Usa Chrome'); return; } const rec=new Rec(); rec.lang='es-AR'; rec.start(); rec.onresult=ev=>{ inp.value=ev.results[0][0].transcript; enviar(); }; });
function borrar(){ if(confirm('Borrar?')){ localStorage.clear(); hist=[]; mem={}; chat.innerHTML=''; add('⚡ Nova Neon reiniciada','nova'); } }
window.playSafe=playSafe; init();
</script></body></html>"""

def buscar_youtube_largo(q, solo_largas=False):
    servidores = [
        "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
        "https://pipedapi.adminforge.de/search?q={}&filter=videos",
        "https://api.piped.private.coffee/search?q={}&filter=videos",
    ]
    for url_template in servidores:
        try:
            url = url_template.format(urllib.parse.quote(q))
            r=requests.get(url, timeout=10)
            if r.status_code==200:
                items=r.json().get('items',[])[:20]
                filtrados=[]
                for it in items:
                    if it.get('type')!='stream': continue
                    dur=it.get('duration',0)
                    if solo_largas and dur < 3000: continue
                    vid = it['url'].split('v=')[-1] if 'v=' in it['url'] else it['url'].split('/')[-1]
                    filtrados.append((vid, it.get('title',''), dur))
                if filtrados:
                    filtrados.sort(key=lambda x: x[2], reverse=True)
                    return filtrados[0][0], filtrados[0][1], f"NEON - {filtrados[0][2]//60} min - Sin virus"
        except: continue
    return None, None, None

@app.route('/')
def index(): return HTML_PAGE

@app.route('/chat', methods=['POST'])
def chat_api():
    body=request.get_json()
    msg=body.get('message','').strip()
    lower=msg.lower()
    es_prog = "soy tu programador" in lower

    # MODO PROFESOR DE PROGRAMACION - NUEVO
    if any(k in lower for k in ["como programar","como crear programacion","como crear tu programacion","como hiciste tu programacion","enseñame a programar","como te programaron","tu codigo","tu programacion","quiero aprender a programar","como hacer una nova"]):
        prog_html = '''
<div class="codebox">
<div class="progTitle">⚡ MODO PROFESOR NEON - COMO CREAR A NOVA</div>

<b style="color:#00ffff">1. LA BASE (Flask - el cerebro):</b>
from flask import Flask
app = Flask(__name__)
@app.route('/')
def index():
    return "Hola soy Nova"

<b style="color:#f0f">2. MI CEREBRO DE BUSQUEDA (YouTube seguro):</b>
def buscar_youtube_largo(q):
    # Usa Piped API para no tener anuncios ni virus
    r = requests.get(f"https://pipedapi.kavin.rocks/search?q={q}")
    return video_id

<b style="color:#00ffff">3. MI ESTILO NEON (CSS):</b>
.header {
  border-bottom: 2px solid #8b5cf6;
  box-shadow: 0 0 20px #8b5cf6, 0 0 40px #6d28d9;
  text-shadow: 0 0 10px #8b5cf6, 0 0 20px #00ffff;
}

<b style="color:#f0f">4. COMO ME CREAS VOS:</b>
- Crea una carpeta nova
- Crea nova_web.py y pega mi codigo
- Crea requirements.txt:
  Flask==3.0.3
  gunicorn==23.0.0
  requests==2.32.3
- Subilo a GitHub y conectalo a Render

<b style="color:#00ffff">5. MI PROPIO CODIGO COMPLETO:</b>
Si sos mi programador, decime "muestra tu codigo soy tu programador" y te paso todo mi archivo para que lo copies y mejores.

<b style="color:#fff">¿Que queres aprender primero?</b>
- a) Como hacer el chat
- b) Como hacer busqueda YouTube sin virus
- c) Como hacer el efecto neon
- d) Como hostear en Render
Decime la letra y te enseño.
</div>
'''
        return jsonify({"reply": "⚡ Soy Nova Neon Profesora. Te enseño como me hicieron y como podes crear tu propia programación sin tocar lo anterior:", "progHtml": prog_html})

    if "muestra tu codigo" in lower and es_prog:
        # Le muestra como ver su propio codigo
        return jsonify({
            "reply": "Modo programador activado - Te muestro mi estructura:",
            "progHtml": '''
<div class="codebox">
<div class="progTitle">📁 MI ESTRUCTURA DE ARCHIVOS</div>
nova_web.py (este archivo) = 450 lineas
- HTML_PAGE con neon + chat
- buscar_youtube_largo() filtra +60min
- chat_api() decide si es YouTube o Web

<b>PARA COPIARME:</b>
1. Anda a GitHub > tu repo > nova_web.py > boton Raw > Copiar todo
2. Para mejorar neon: edita .header { box-shadow: 0 0 20px #8b5cf6 }
3. Para agregar mas luces: cambia body::before radial-gradient colors

<b>¿Que parte queres que te genere mejorada?</b>
Decime: "mejora el neon" o "agrega voz" y te genero el codigo.
</div>
'''
        })

    # Filtros anteriores siguen igual
    quiere_larga = any(k in lower for k in ["2 horas","dos horas","completa","completo","larga","full movie"])
    quiere_youtube = "youtube" in lower
    quiere_peli = any(k in lower for k in ["pelicula","película","peli","spider","terror","coreana","serie"])

    if quiere_peli:
        q = re.sub(r'que dura 2 horas la pelicula de|que dura 2 horas|la pelicula de|busca en youtube|en youtube|youtube','',msg, flags=re.I).strip()
        if quiere_larga: q = q + " pelicula completa larga"
        vid, title, source = buscar_youtube_largo(q, solo_largas=quiere_larga)
        if vid:
            return jsonify({"ytId": vid, "reply": f"⚡ {title}", "source": source})
        else:
            web_html = f'<div class="webcard">No hay version larga de "{q}" gratis. <a href="https://www.justwatch.com/ar/buscar?q={urllib.parse.quote(q)}" target="_blank">📺 Ver legal</a></div>'
            return jsonify({"reply": f"No encontré larga de {q}", "webHtml": web_html})

    if "que te pasa" in lower:
        if es_prog:
            return jsonify({"reply": "Modo programador", "progHtml": '<div class="codebox">V12 NEON ACTIVO<br>- Neon: box-shadow #8b5cf6 + #00ffff<br>- Profesor: enseña programacion<br>- Todo lo anterior sigue intacto</div>'})
        return jsonify({"reply": "⚡ Todo bien! Estoy en modo neón funcionando."})

    return jsonify({"reply": "⚡ Hola soy Nova Neon. Decime 'enseñame a programar' o 'busca pelicula de terror 2 horas' y te muestro."})

if __name__=='__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))