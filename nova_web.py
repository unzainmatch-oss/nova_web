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
body{background:#050508;color:#e0e0ff;font-family:'Segoe UI',sans-serif;margin:0;padding:0;display:flex;flex-direction:column;height:100vh}
.header{padding:14px;text-align:center;border-bottom:1px solid #1a1a2e;background:#0a0a14;display:flex;justify-content:space-between;align-items:center}
.header h1{margin:0;font-size:18px;letter-spacing:2px;color:#7c8bff}
#chat{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:88%;padding:13px 15px;border-radius:18px;line-height:1.4;font-size:15px;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:#7c3aed;color:#fff;border-bottom-right-radius:6px}
.nova{align-self:flex-start;background:#151528;border:1px solid #222244;border-bottom-left-radius:6px}
.nova img{max-width:100%;border-radius:12px;margin-top:10px;display:block}
.inputBar{display:flex;gap:8px;padding:12px;background:#0a0a14;border-top:1px solid #1a1a2e}
input{flex:1;padding:14px;border-radius:12px;border:1px solid #333;background:#1a1a2a;color:#fff;font-size:15px}
button{padding:13px 16px;border-radius:12px;border:none;background:#7c3aed;color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#222244}
.yt-box{background:#000;border-radius:12px;overflow:hidden;margin-top:10px;position:relative}
.yt-box iframe{width:100%;height:220px;border:none}
.yt-controls{display:flex;gap:8px;padding:8px;background:#111}
.yt-controls button{background:#222;font-size:12px;padding:8px 12px}
.cineMode{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cineMode iframe{height:100%!important;flex:1}
</style>
</head>
<body>
<div class="header">
<h1>NOVA</h1>
<button onclick="borrar()" style="background:#222;font-size:11px;padding:6px 10px;border-radius:8px;border:none;color:#fff">Borrar</button>
</div>
<div id="chat"></div>
<div class="inputBar">
<input id="prompt" placeholder="Escribí algo..." onkeydown="if(event.key==='Enter')enviar()">
<button id="mic" onclick="escuchar()">🎤</button>
<button onclick="enviar()">➤</button>
</div>
<script>
let historial = JSON.parse(localStorage.getItem('nova_hist')||'[]');
let memoria = JSON.parse(localStorage.getItem('nova_mem')||'{}');
const chat = document.getElementById('chat');
function init(){
  if(historial.length===0){ addMsg('Hola soy Nova, como puedo ayudarte?','nova'); }
  else{ historial.forEach(m=>addMsg(m.text,m.quien,m.html)); }
}
function addMsg(text, quien, esHtml=false){
  const div=document.createElement('div');
  div.className='msg '+quien;
  if(esHtml) div.innerHTML=text; else div.innerText=text;
  chat.appendChild(div); chat.scrollTop=chat.scrollHeight;
  if(historial.length>80) historial.shift();
  historial.push({text, quien, html:esHtml});
  localStorage.setItem('nova_hist', JSON.stringify(historial));
  return div;
}
function extractYT(url){
  const r=/(?:youtube\\.com.*v=|youtu\\.be\\/)([^&\\s?]+)/; const m=url.match(r); return m?m[1]:null;
}
async function enviar(){
  const inp=document.getElementById('prompt'); let texto=inp.value.trim(); if(!texto) return;
  if(texto.toLowerCase().startsWith('me llamo ')){
    const nombre=texto.substring(9).trim(); memoria.nombre=nombre; localStorage.setItem('nova_mem',JSON.stringify(memoria));
    addMsg(texto,'user'); addMsg(`Perfecto ${nombre}, ya me acuerdo de vos.`, 'nova'); inp.value=''; return;
  }
  addMsg(texto,'user'); inp.value='';
  const ytId=extractYT(texto);
  if(ytId){
    const ytHtml=`Modo cine 🎬<div class="yt-box" id="box-${ytId}"><iframe src="https://www.youtube-nocookie.com/embed/${ytId}?autoplay=1&modestbranding=1&rel=0" allowfullscreen></iframe><div class="yt-controls"><button onclick="document.getElementById('box-${ytId}').classList.toggle('cineMode')">🎬 Cine</button><button onclick="document.getElementById('box-${ytId}').querySelector('iframe').requestFullscreen()">⛶ Full</button></div></div>`;
    addMsg(ytHtml,'nova',true); return;
  }
  const loading=addMsg('...','nova');
  try{
    const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:texto, memoria, historial:historial.slice(-8)})});
    const data=await res.json(); loading.remove();
    if(data.imageUrl){ addMsg(`${data.reply}<br><img src="${data.imageUrl}" onclick="window.open(this.src)">`,'nova',true); }
    else if(data.youtubeId){ const h=`${data.reply}<div class="yt-box" id="box-${data.youtubeId}"><iframe src="https://www.youtube-nocookie.com/embed/${data.youtubeId}?autoplay=1&modestbranding=1&rel=0" allowfullscreen></iframe><div class="yt-controls"><button onclick="document.getElementById('box-${data.youtubeId}').classList.toggle('cineMode')">🎬 Cine</button><button onclick="document.getElementById('box-${data.youtubeId}').querySelector('iframe').requestFullscreen()">⛶ Full</button></div></div>`; addMsg(h,'nova',true); }
    else{ addMsg(data.reply,'nova'); }
  }catch(e){ loading.innerText='Error, probá de nuevo'; }
}
function escuchar(){ const Rec=window.SpeechRecognition||window.webkitSpeechRecognition; if(!Rec){alert('Usá Chrome');return;} const rec=new Rec(); rec.lang='es-AR'; rec.start(); rec.onresult=(e)=>{document.getElementById('prompt').value=e.results[0][0].transcript; enviar();}; }
function borrar(){ if(confirm('¿Borrar memoria?')){localStorage.clear(); historial=[]; memoria={}; chat.innerHTML=''; addMsg('Hola soy Nova, como puedo ayudarte?','nova');}}
init();
</script>
</body>
</html>
"""

def get_ia_response(prompt):
    # Intenta 3 servidores gratis diferentes
    # 1) Pollinations POST
    try:
        r = requests.post("https://text.pollinations.ai/openai",
            json={"model":"openai","messages":[{"role":"user","content":prompt}]}, timeout=12)
        if r.status_code==200 and 'choices' in r.json():
            return r.json()['choices'][0]['message']['content']
    except: pass
    # 2) Pollinations GET simple (mucho más estable)
    try:
        encoded = urllib.parse.quote(prompt[:1500])
        r = requests.get(f"https://text.pollinations.ai/{encoded}?model=openai", timeout=12)
        if r.status_code==200 and len(r.text)>10:
            return r.text
    except: pass
    # 3) Fallback DuckDuckGo AI
    try:
        r = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(prompt)}&format=json", timeout=8)
        txt = r.json().get('AbstractText')
        if txt: return txt
    except: pass
    return None

def get_clima(ciudad="Formosa"):
    try:
        # wttr.in es gratis y sin key
        r = requests.get(f"https://wttr.in/{ciudad}?format=%C+%t+%w+%h", timeout=8)
        if r.status_code==200:
            return f"En {ciudad} ahora: {r.text}"
    except: pass
    return None

def buscar_web(query):
    try:
        r = requests.get(f"https://es.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query)}", timeout=8)
        if r.status_code==200:
            j=r.json()
            if j.get('extract'): return j['extract']
    except: pass
    try:
        r = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1", timeout=8)
        j=r.json()
        if j.get('AbstractText'): return j['AbstractText']
        if j.get('RelatedTopics') and len(j['RelatedTopics'])>0:
            t=j['RelatedTopics'][0]
            if isinstance(t,dict) and t.get('Text'): return t['Text']
    except: pass
    return None

def extract_yt_id(text):
    m = re.search(r'(?:youtube\.com.*v=|youtu\.be\/)([^&\s?]+)', text)
    return m.group(1) if m else None

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/chat', methods=['POST'])
def chat_api():
    body = request.get_json()
    user_msg = body.get('message','').strip()
    memoria = body.get('memoria',{})
    lower = user_msg.lower()

    yt_id = extract_yt_id(user_msg)
    if yt_id:
        return jsonify({"reply": "Abriendo en modo cine:", "youtubeId": yt_id})

    # CLIMA - detección directa
    if "clima" in lower or "temperatura" in lower or "como esta el dia" in lower:
        ciudad = "Formosa"
        if "formosa" in lower: ciudad="Formosa"
        elif "buenos aires" in lower: ciudad="Buenos Aires"
        clima = get_clima(ciudad)
        if clima:
            return jsonify({"reply": f"{clima} 🌤️\n\n¿Querés que busque el pronóstico de toda la semana?"})
        else:
            buscado = buscar_web(f"clima {ciudad}")
            if buscado: return jsonify({"reply": buscado})

    # IMAGENES
    if any(k in lower for k in ["imagen","foto","dibuja","crea","genera","caniche","perro","gato"] ) and len(user_msg.split())<=25:
        # Evitar que "como estas" active imagen
        if "como estas" not in lower and "como estás" not in lower and "clima" not in lower:
            prompt_img = re.sub(r'crea una imagen de|genera|imagen de|foto de|dibuja','', user_msg, flags=re.I).strip()
            if len(prompt_img)<2: prompt_img=user_msg
            encoded = urllib.parse.quote(f"{prompt_img}, ultra detailed, photorealistic")
            seed = random.randint(1, 999999)
            image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&model=turbo&nologo=true"
            nombre = memoria.get('nombre','')
            pref = f"{nombre}, " if nombre else ""
            return jsonify({"reply": f"{pref}acá tenés tu imagen de {prompt_img}", "imageUrl": image_url})

    # PREGUNTAS DE MEMORIA
    if "quien soy" in lower or "quién soy" in lower:
        if memoria.get('nombre'): return jsonify({"reply": f"Sos {memoria['nombre']}. Me lo dijiste y lo guardé, me acuerdo de vos."})
        else: return jsonify({"reply": "Todavía no me dijiste tu nombre. Decime 'me llamo...' y lo recuerdo para siempre."})
    if "te acordas" in lower or "te acuerdas" in lower:
        if memoria.get('nombre'): return jsonify({"reply": f"Sí, te llamás {memoria['nombre']}. ¿Qué más querés que recuerde?"})
        else: return jsonify({"reply": "Estoy aprendiendo de vos. Decime tu nombre o decime 'recordá que...'."})

    # RESPUESTA GENERAL con IA + fallback
    mem_text = f"Usuario se llama {memoria['nombre']}. " if memoria.get('nombre') else ""
    prompt_final = f"{mem_text} Usuario dice: {user_msg}. Responde como Nova, asistente amigable argentino, corto, útil. Si te preguntan como estas, responde bien y pregunta como podes ayudar."

    ia = get_ia_response(prompt_final)
    
    if not ia:
        # Fallback sin IA: respuestas locales inteligentes
        if "como estas" in lower or "cómo estás" in lower or "como andas" in lower:
            nombre = memoria.get('nombre','')
            ia = f"Hola {nombre}! Estoy muy bien, lista para ayudarte. ¿En qué te ayudo hoy?" if nombre else "¡Hola! Estoy muy bien, gracias por preguntar. ¿Cómo puedo ayudarte hoy?"
        else:
            # Buscar en internet
            buscado = buscar_web(user_msg)
            if buscado:
                ia = buscado[:700]
            else:
                ia = "Hola soy Nova, como puedo ayudarte? Decime qué necesitás: puedo buscar info, crear imágenes, abrir YouTube en modo cine, o recordar cosas de vos."

    return jsonify({"reply": ia})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))