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
.cmd{font-size:12px;color:#666;margin:4px 0}
</style>
</head>
<body>
<div class="header">
<h1>NOVA</h1>
<div style="display:flex;gap:6px">
<button onclick="borrarMemoria()" style="background:#222;font-size:11px;padding:6px 10px">Borrar memoria</button>
</div>
</div>
<div id="chat"></div>
<div class="inputBar">
<input id="prompt" placeholder="Escribí algo..." onkeydown="if(event.key==='Enter')enviar()">
<button id="mic" onclick="escuchar()">🎤</button>
<button onclick="enviar()">➤</button>
</div>
<script>
let historial = JSON.parse(localStorage.getItem('nova_historial')||'[]');
let memoria = JSON.parse(localStorage.getItem('nova_memoria')||'{}');
const chat = document.getElementById('chat');

function init(){
  if(historial.length===0){
    addMsg('Hola soy Nova, como puedo ayudarte?','nova');
  }else{
    historial.forEach(m=>addMsg(m.text, m.quien, m.html));
  }
}
function addMsg(text, quien, esHtml=false){
  const div=document.createElement('div');
  div.className='msg '+quien;
  if(esHtml) div.innerHTML=text; else div.innerText=text;
  chat.appendChild(div);
  chat.scrollTop=chat.scrollHeight;
  // guardar
  if(historial.length>100) historial.shift();
  historial.push({text, quien, html:esHtml});
  localStorage.setItem('nova_historial', JSON.stringify(historial));
  return div;
}
function extractYoutubeId(url){
  const reg = /(?:youtube\.com.*v=|youtu\.be\/|youtube\.com\/embed\/)([^&\s?]+)/;
  const m = url.match(reg);
  return m?m[1]:null;
}
async function enviar(){
  const inp=document.getElementById('prompt');
  let texto=inp.value.trim();
  if(!texto) return;
  // Comandos locales
  if(texto.toLowerCase().startsWith('me llamo ')){
    const nombre = texto.substring(9).trim();
    memoria.nombre=nombre;
    localStorage.setItem('nova_memoria', JSON.stringify(memoria));
    addMsg(texto,'user');
    addMsg(`Perfecto ${nombre}, ya me acuerdo de vos. De ahora en más te digo por tu nombre.`,'nova');
    inp.value=''; return;
  }
  if(texto.toLowerCase().startsWith('recorda que ')){
    const dato = texto.substring(11);
    memoria.datos = memoria.datos||[]; memoria.datos.push(dato);
    localStorage.setItem('nova_memoria', JSON.stringify(memoria));
    addMsg(texto,'user');
    addMsg(`Listo, recordado: "${dato}"`,'nova');
    inp.value=''; return;
  }

  addMsg(texto,'user');
  inp.value='';

  // Si es link de youtube, modo cine directo
  const ytId = extractYoutubeId(texto);
  if(ytId){
    const ytHtml = `
      <div>Modo cine activado 🎬</div>
      <div class="yt-box" id="box-${ytId}">
        <iframe src="https://www.youtube-nocookie.com/embed/${ytId}?autoplay=1&modestbranding=1&rel=0&iv_load_policy=3" allowfullscreen allow="autoplay; fullscreen"></iframe>
        <div class="yt-controls">
          <button onclick="document.getElementById('box-${ytId}').classList.toggle('cineMode')">🎬 Modo Cine</button>
          <button onclick="document.getElementById('box-${ytId}').querySelector('iframe').requestFullscreen()">⛶ Pantalla Completa</button>
          <button onclick="this.closest('.msg').remove()">✕ Cerrar</button>
        </div>
      </div>`;
    addMsg(ytHtml,'nova',true);
    return;
  }

  const loading=addMsg('...','nova');
  try{
    const res=await fetch('/chat',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message:texto, memoria:memoria, historial:historial.slice(-10)})
    });
    const data=await res.json();
    loading.remove();
    if(data.imageUrl){
      addMsg(`${data.reply}<br><img src="${data.imageUrl}" onclick="window.open(this.src,'_blank')">`,'nova',true);
    }else if(data.youtubeId){
      const ytHtml = `
        <div>${data.reply}</div>
        <div class="yt-box" id="box-${data.youtubeId}">
          <iframe src="https://www.youtube-nocookie.com/embed/${data.youtubeId}?autoplay=1&modestbranding=1&rel=0" allowfullscreen></iframe>
          <div class="yt-controls">
            <button onclick="document.getElementById('box-${data.youtubeId}').classList.toggle('cineMode')">🎬 Modo Cine</button>
            <button onclick="document.getElementById('box-${data.youtubeId}').querySelector('iframe').requestFullscreen()">⛶ Pantalla Completa</button>
          </div>
        </div>`;
      addMsg(ytHtml,'nova',true);
    }else{
      addMsg(data.reply,'nova');
    }
  }catch(e){ loading.innerText='Error, probá de nuevo'; }
}
function escuchar(){
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Rec){ alert('Usá Chrome'); return; }
  const rec=new Rec(); rec.lang='es-AR'; rec.start();
  rec.onresult=(e)=>{ document.getElementById('prompt').value=e.results[0][0].transcript; enviar(); };
}
function borrarMemoria(){
  if(confirm('¿Borrar todo lo que recuerdo de vos?')){
    localStorage.clear(); historial=[]; memoria={}; chat.innerHTML=''; addMsg('Hola soy Nova, como puedo ayudarte?','nova');
  }
}
init();
</script>
</body>
</html>
"""

SYSTEM_PROMPT = """
Sos Nova, asistente personal. Hablas argentino casual. 
Tu saludo inicial SIEMPRE es: "Hola soy Nova, como puedo ayudarte?"
No digas "tipo Jarvis", no digas "asistente tipo". Solo sos Nova.

Reglas:
- Recordás el nombre y datos del usuario si te los da.
- Si no sabés algo, decí "No lo tengo a mano, pero lo busco" y el sistema buscará en internet.
- Respondé corto, útil.
- Si te piden imagen, generala.
"""

def buscar_en_internet(query):
    try:
        # DuckDuckGo sin API key
        r = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1&skip_disambig=1", timeout=8)
        data = r.json()
        abstract = data.get('AbstractText') or data.get('Abstract') or ""
        if abstract:
            return abstract
        # fallback Wikipedia
        r2 = requests.get(f"https://es.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query)}", timeout=8)
        if r2.status_code==200:
            return r2.json().get('extract','')
    except:
        pass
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
    historial = body.get('historial',[])
    
    lower = user_msg.lower()
    # Detectar youtube en cualquier texto
    yt_id = extract_yt_id(user_msg)
    if yt_id:
        return jsonify({"reply": f"Abriendo video en modo cine:", "youtubeId": yt_id})

    quiere_imagen = any(k in lower for k in ["imagen","foto","dibuja","crea","genera","perro","gato","paisaje"])

    if quiere_imagen and len(user_msg.split()) < 20:  # si parece pedido de imagen
        prompt_img = user_msg
        for w in ["crea una imagen de","crea una imagen","crea un","crea","genera una imagen de","genera","imagen de","foto de","dibuja"]:
            prompt_img = re.sub(w,"",prompt_img, flags=re.I).strip()
        encoded = urllib.parse.quote(f"{prompt_img}, ultra detailed, photorealistic")
        seed = random.randint(1, 999999)
        image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&model=turbo&nologo=true"
        # Respuesta con memoria
        nombre = memoria.get('nombre','')
        prefix = f"{nombre}, " if nombre else ""
        reply = f"{prefix}acá tenés tu imagen de {prompt_img}"
        return jsonify({"reply": reply, "imageUrl": image_url})

    # Chat con memoria + búsqueda
    # Construir contexto con memoria
    mem_text = ""
    if memoria.get('nombre'):
        mem_text += f"El usuario se llama {memoria['nombre']}. "
    if memoria.get('datos'):
        mem_text += "Cosas que recordás del usuario: " + ", ".join(memoria['datos'][-5:]) + ". "

    # Historial corto
    hist_text = "\n".join([f"{h['quien']}: {h['text'][:150]}" for h in historial[-6:]])

    prompt_final = f"{SYSTEM_PROMPT}\nContexto memoria: {mem_text}\nHistorial reciente:\n{hist_text}\n\nUsuario dice: {user_msg}"

    reply_text = ""
    try:
        r = requests.post("https://text.pollinations.ai/openai",
            json={"model":"openai","messages":[{"role":"user","content": prompt_final}]},
            timeout=15)
        if r.status_code==200:
            reply_text = r.json()['choices'][0]['message']['content']
            # Si el modelo dice no saber, buscar
            if any(frase in reply_text.lower() for frase in ["no sé","no lo sé","no tengo información","no conozco","no estoy seguro"]):
                buscado = buscar_en_internet(user_msg)
                if buscado:
                    reply_text = f"{buscado[:600]}"
        else:
            reply_text = "Estoy acá, ¿cómo te ayudo?"
    except:
        # Fallback con búsqueda
        buscado = buscar_en_internet(user_msg)
        if buscado:
            reply_text = buscado[:700]
        else:
            # Respuesta con memoria si pregunta quien es
            if "quien soy" in lower or "quién soy" in lower:
                if memoria.get('nombre'):
                    reply_text = f"Sos {memoria['nombre']}. Me dijiste que te llame así y me acuerdo."
                else:
                    reply_text = "Todavía no me dijiste tu nombre. Decime 'me llamo...' y me acuerdo para siempre."
            elif "te acordas" in lower or "te acuerdas" in lower:
                if memoria.get('datos'):
                    reply_text = f"Sí, me acuerdo: {', '.join(memoria['datos'][-3:])}"
                elif memoria.get('nombre'):
                    reply_text = f"Sí, te llamás {memoria['nombre']}."
                else:
                    reply_text = "Me estás enseñando todavía. Decime 'recordá que...' y lo guardo."
            else:
                reply_text = "Hola soy Nova, como puedo ayudarte?"

    return jsonify({"reply": reply_text})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))