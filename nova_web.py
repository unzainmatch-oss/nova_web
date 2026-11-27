import os, random, urllib.parse, re, requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova</title>
<style>
body{background:#050508;color:#e0e0ff;font-family:sans-serif;margin:0;display:flex;flex-direction:column;height:100vh}
.header{padding:12px;text-align:center;border-bottom:1px solid #222;background:#0a0a14;display:flex;justify-content:space-between}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:88%;padding:12px 14px;border-radius:16px;font-size:15px;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:#7c3aed;color:#fff}
.nova{align-self:flex-start;background:#151528;border:1px solid #222}
.nova img{max-width:100%;border-radius:12px;margin-top:8px}
.inputBar{display:flex;gap:8px;padding:10px;background:#0a0a14;border-top:1px solid #222}
input{flex:1;padding:14px;border-radius:12px;border:1px solid #333;background:#1a1a2a;color:#fff;font-size:16px}
button{padding:14px 18px;border-radius:12px;border:none;background:#7c3aed;color:#fff;font-weight:bold}
#mic{background:#222244}
.yt-box{background:#000;border-radius:12px;overflow:hidden;margin-top:8px}
.yt-box iframe{width:100%;height:220px;border:none}
.yt-controls{display:flex;gap:6px;padding:6px;background:#111}
.yt-controls button{background:#222;font-size:12px;padding:6px 10px}
.cineMode{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cineMode iframe{height:100%!important;flex:1}
</style>
</head>
<body>
<div class="header"><b style="color:#7c8bff;letter-spacing:2px">NOVA</b><button onclick="borrar()" style="background:#222;font-size:11px;padding:6px 10px">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar">
<input id="prompt" type="text" placeholder="Escribí algo..." autocomplete="off">
<button id="mic">🎤</button>
<button id="send">➤</button>
</div>
<script>
let historial = JSON.parse(localStorage.getItem('nova_hist')||'[]');
let memoria = JSON.parse(localStorage.getItem('nova_mem')||'{}');
const chat = document.getElementById('chat');
const input = document.getElementById('prompt');
const sendBtn = document.getElementById('send');
const micBtn = document.getElementById('mic');

function init(){
  if(historial.length===0){ addMsg('Hola soy Nova, como puedo ayudarte?','nova'); }
  else { historial.forEach(m=>addMsg(m.text,m.quien,m.html)); }
}
function addMsg(text, quien, esHtml=false){
  const div=document.createElement('div'); div.className='msg '+quien;
  if(esHtml) div.innerHTML=text; else div.innerText=text;
  chat.appendChild(div); chat.scrollTop=chat.scrollHeight;
  if(historial.length>80) historial.shift();
  historial.push({text, quien, html:esHtml});
  localStorage.setItem('nova_hist', JSON.stringify(historial));
  return div;
}
function extractYT(url){ const r=/(?:youtube\\.com.*v=|youtu\\.be\\/)([^&\\s?]+)/; const m=url.match(r); return m?m[1]:null; }
function abrirYTid(id){
  const boxId='box-'+id;
  const html=`<div class="yt-box" id="${boxId}"><iframe src="https://www.youtube-nocookie.com/embed/${id}?autoplay=1&modestbranding=1&rel=0" allowfullscreen></iframe><div class="yt-controls"><button onclick="document.getElementById('${boxId}').classList.toggle('cineMode')">🎬 Cine</button><button onclick="document.getElementById('${boxId}').querySelector('iframe').requestFullscreen()">⛶ Full</button><button onclick="document.getElementById('${boxId}').remove()">X</button></div></div>`;
  addMsg(html,'nova',true);
}
async function enviar(){
  let texto = input.value.trim();
  if(!texto) return;
  if(texto.toLowerCase().startsWith('me llamo ')){
    const n=texto.substring(9).trim(); memoria.nombre=n; localStorage.setItem('nova_mem',JSON.stringify(memoria));
    addMsg(texto,'user'); addMsg('Perfecto '+n+', ya me acuerdo de vos.','nova'); input.value=''; return;
  }
  const ytId = extractYT(texto);
  if(ytId){ addMsg(texto,'user'); input.value=''; abrirYTid(ytId); return; }
  addMsg(texto,'user'); input.value='';
  const loading=addMsg('...','nova');
  try{
    const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:texto, memoria:memoria})});
    const data=await res.json(); loading.remove();
    if(data.imageUrl){ addMsg(data.reply+'<br><img src="'+data.imageUrl+'" onclick="window.open(this.src)">','nova',true); }
    else if(data.youtubeUI){ addMsg(data.reply + '<br><br>👉 Pegá el link de YouTube acá arriba y lo abro en modo cine. Ej: https://youtu.be/dQw4w9WgXcQ','nova'); }
    else if(data.youtubeId){ abrirYTid(data.youtubeId); }
    else { addMsg(data.reply,'nova'); }
  }catch(e){ loading.remove(); addMsg('Error de conexión, probá de nuevo','nova'); }
}
sendBtn.addEventListener('click', enviar);
input.addEventListener('keydown', (e)=>{ if(e.key==='Enter'){ e.preventDefault(); enviar(); } });
micBtn.addEventListener('click', ()=>{
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Rec){ alert('Usá Chrome'); return; }
  const rec=new Rec(); rec.lang='es-AR'; rec.start();
  rec.onresult=(ev)=>{ input.value=ev.results[0][0].transcript; enviar(); };
});
function borrar(){ if(confirm('¿Borrar todo?')){ localStorage.clear(); historial=[]; memoria={}; chat.innerHTML=''; addMsg('Hola soy Nova, como puedo ayudarte?','nova'); } }
init();
</script>
</body>
</html>
"""

def get_ia(prompt):
    try:
        r = requests.post("https://text.pollinations.ai/openai", json={"model":"openai","messages":[{"role":"user","content":prompt}]}, timeout=10)
        if r.status_code==200 and 'choices' in r.json():
            return r.json()['choices'][0]['message']['content']
    except: pass
    try:
        enc = urllib.parse.quote(prompt[:1200])
        r = requests.get(f"https://text.pollinations.ai/{enc}?model=openai", timeout=10)
        if r.status_code==200 and len(r.text)>10:
            return r.text
    except: pass
    return None

def get_clima():
    try:
        r = requests.get("https://wttr.in/Formosa?format=%C+%t&m", timeout=6)
        if r.status_code==200:
            return r.text
    except: pass
    return None

def limpiar(q):
    q=q.lower()
    for w in ["que sabes de","qué sabes de","quien es","quién es","dime","decime","busca","info de"]:
        q=q.replace(w,"")
    return q.strip()

def buscar_wiki(q):
    q=limpiar(q)
    for lang in ["es","en"]:
        try:
            r=requests.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(q)}", timeout=6)
            if r.status_code==200 and r.json().get('extract'):
                return r.json()['extract']
        except: pass
    return None

def extract_yt_id(text):
    m=re.search(r'(?:youtube\.com.*v=|youtu\.be\/)([^&\s?]+)', text)
    return m.group(1) if m else None

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/chat', methods=['POST'])
def chat_api():
    body=request.get_json()
    user_msg=body.get('message','').strip()
    memoria=body.get('memoria',{})
    lower=user_msg.lower()

    yt_id=extract_yt_id(user_msg)
    if yt_id:
        return jsonify({"youtubeId": yt_id, "reply":""}