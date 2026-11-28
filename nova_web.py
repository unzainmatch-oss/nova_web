import os, random, urllib.parse, re, requests
from flask import Flask, request, jsonify
app = Flask(__name__)

HTML_PAGE = """
<!DOCTYPE html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V15</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
body{background:#050510;color:#e8e8ff;font-family:system-ui;margin:0;display:flex;flex-direction:column;height:100vh;overflow:hidden}
body::before{content:'';position:fixed;top:0;left:0;width:100%;height:100%;background:radial-gradient(circle at 20% 30%, rgba(109,40,217,0.15), transparent 40%), radial-gradient(circle at 80% 70%, rgba(0,255,255,0.12), transparent 40%);pointer-events:none;z-index:0}
.header{padding:14px;background:rgba(13,13,26,0.95);border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;box-shadow:0 0 20px #8b5cf6;z-index:1;position:relative}
.header b{font-family:'Orbitron';letter-spacing:4px;color:#fff;text-shadow:0 0 10px #8b5cf6,0 0 20px #00ffff}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px;z-index:1;position:relative}
.msg{max-width:92%;padding:12px 15px;border-radius:16px;font-size:15px;line-height:1.45;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6);color:#fff;box-shadow:0 0 15px #6d28d9;border:1px solid #a78bfa}
.nova{align-self:flex-start;background:rgba(23,23,42,0.9);border:1px solid #8b5cf6;box-shadow:0 0 10px rgba(139,92,246,0.5)}
.inputBar{display:flex;gap:8px;padding:12px;background:rgba(13,13,26,0.95);border-top:2px solid #00ffff;z-index:1;position:relative}
input{flex:1;padding:14px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none}
button{padding:14px 18px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#1e293b;border-color:#00ffff}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff}
.yt iframe{width:100%;height:240px;border:none}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111}
.cine{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe{height:100%!important;flex:1}
.thinking{display:flex;align-items:center;gap:8px;color:#00ffff}
.dot{width:7px;height:7px;background:#00ffff;border-radius:50%;animation:bounce 1.4s infinite}
@keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
.safe{font-size:10px;color:#0f0;background:#002200;padding:4px 8px;border-radius:20px;border:1px solid #0f0}
.codebox{background:#08081a;border:2px solid #00ffff;border-radius:12px;padding:14px;font-size:11px;margin-top:10px;white-space:pre-wrap;color:#a5f3fc;font-family:monospace;max-height:500px;overflow-y:auto}
.progTitle{color:#ff00ff;font-family:'Orbitron';font-size:13px}
.creatorBadge{font-size:10px;color:#000;background:linear-gradient(90deg,#ff0,#f0f);padding:3px 8px;border-radius:10px;font-weight:900}
</style></head>
<body>
<div class="header"><b>NOVA NEON V15 - YAMIL</b><button onclick="borrar()" style="font-size:10px;padding:6px 10px">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar"><input id="inp" placeholder="soy tu programador yamil, dame codigo mejorado"><button id="mic">MIC</button><button id="send">></button></div>
<script>
let hist=JSON.parse(localStorage.getItem('h')||'[]');
let mem=JSON.parse(localStorage.getItem('m')||'{}');
const chat=document.getElementById('chat');
function add(t,q,html=false){
  const d=document.createElement('div');
  d.className='msg '+q;
  if(html) d.innerHTML=t; else d.innerText=t;
  chat.appendChild(d);
  chat.scrollTop=chat.scrollHeight;
  hist.push({t,q,html});
  localStorage.setItem('h',JSON.stringify(hist));
  return d;
}
function init(){
  if(hist.length===0){
    add('⚡ Hola Yamil, mi creador. Soy V15 y ya te reconozco. Decime: dame todo tu codigo mejorado','nova');
  } else {
    hist.forEach(x=>add(x.t,x.q,x.html));
  }
}
function playSafe(id,title,source){
  const bid='yt-'+id+'-'+Date.now();
  const html='<div><span class="safe">✓ '+source+'</span><br>'+(title||'Video')+'</div><div class="yt" id="'+bid+'"><iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1" sandbox="allow-scripts allow-same-origin allow-presentation allow-fullscreen" allowfullscreen></iframe><div class="ctrl"><button onclick="document.getElementById(\\''+bid+'\\').classList.toggle(\\'cine\\')">Cine</button><button onclick="document.getElementById(\\''+bid+'\\').querySelector(\\'iframe\\').requestFullscreen()">Full</button><button onclick="document.getElementById(\\''+bid+'\\').remove()">X</button></div></div>';
  add(html,'nova',true);
}
function showThinking(){
  return add('<div class="thinking"><span>⚡ Nova pensando</span><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>','nova',true);
}
async function enviar(){
  let txt=document.getElementById('inp').value.trim();
  if(!txt) return;
  if(txt.toLowerCase().startsWith('me llamo ')){
    const n=txt.slice(9).trim();
    mem.nombre=n;
    localStorage.setItem('m',JSON.stringify(mem));
    add(txt,'user');
    add('Perfecto '+n+'!','nova');
    document.getElementById('inp').value='';
    return;
  }
  add(txt,'user');
  document.getElementById('inp').value='';
  const load=showThinking();
  try{
    const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:txt, memoria:mem})});
    const data=await r.json();
    load.remove();
    if(data.ytId){ playSafe(data.ytId, data.reply, data.source); }
    else if(data.progHtml){ add(data.reply + data.progHtml,'nova',true); }
    else { add(data.reply,'nova'); }
  }catch(e){ load.remove(); add('Error de red','nova'); }
}
document.getElementById('send').addEventListener('click', enviar);
document.getElementById('inp').addEventListener('keydown', e=>{ if(e.key==='Enter'){ e.preventDefault(); enviar(); }});
document.getElementById('mic').addEventListener('click', ()=>{
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Rec){ alert('Usa Chrome'); return; }
  const rec=new Rec(); rec.lang='es-AR'; rec.start();
  rec.onresult=ev=>{ document.getElementById('inp').value=ev.results[0][0].transcript; enviar(); };
});
function borrar(){
  if(confirm('Borrar?')){
    localStorage.clear(); hist=[]; mem={}; chat.innerHTML='';
    add('⚡ Nova reiniciada','nova');
  }
}
init();
</script>
</body></html>
"""

def buscar_youtube_largo(q, solo_largas=False):
    servidores = [
        "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
        "https://pipedapi.adminforge.de/search?q={}&filter=videos",
        "https://api.piped.private.coffee/search?q={}&filter=videos",
    ]
    for url_template in servidores:
        try:
            url = url_template.format(urllib.parse.quote(q))
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                items = r.json().get('items', [])[:20]
                filtrados = []
                for it in items:
                    if it.get('type') != 'stream':
                        continue
                    dur = it.get('duration', 0)
                    if solo_largas and dur < 3000:
                        continue
                    vid = it['url'].split('v=')[-1] if 'v=' in it['url'] else it['url'].split('/')[-1]
                    filtrados.append((vid, it.get('title',''), dur))
                if filtrados:
                    filtrados.sort(key=lambda x: x[2], reverse=True)
                    return filtrados[0][0], filtrados[0][1], f"NEON {filtrados[0][2]//60}min Seguro"
        except:
            continue
    return None, None, None

def ia_mejorada(prompt, memoria):
    system_prompt = f"Sos Nova Neon V15, creada por Yamil. Memoria: {memoria}. Razonamiento: 1) Piensa paso a paso 2) Si pide peli larga filtra >50min 3) Si es Yamil dale codigo completo. Responde corto en español argentino."
    try:
        r = requests.post("https://text.pollinations.ai/openai", json={"model":"openai","messages":[{"role":"system","content":system_prompt},{"role":"user","content":prompt}]}, timeout=15)
        if r.status_code == 200 and 'choices' in r.json():
            return r.json()['choices'][0]['message']['content']
    except:
        pass
    return None

@app.route('/')
def index():
    return HTML_PAGE

@app.route('/chat', methods=['POST'])
def