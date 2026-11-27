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
.yt-controls{display:flex;gap:6px;padding:8px;background:#111;flex-wrap:wrap}
.yt-controls button{background:#222;font-size:12px;padding:8px 12px}
.cineMode{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cineMode iframe{height:100%!important;flex:1}
.yt-launcher{background:#111;padding:12px;border-radius:12px;margin-top:8px}
.yt-launcher input{width:70%;padding:10px;border-radius:8px;border:1px solid #333;background:#000;color:#fff}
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
function init(){ if(historial.length===0){ addMsg('Hola soy Nova, como puedo ayudarte?','nova'); } else { historial.forEach(m=>addMsg(m.text,m.quien,m.html)); } }
function addMsg(text, quien, esHtml=false){
  const div=document.createElement('div'); div.className='msg '+quien;
  if(esHtml) div.innerHTML=text; else div.innerText=text;
  chat.appendChild(div); chat.scrollTop=chat.scrollHeight;
  if(historial.length>80) historial.shift(); historial.push({text, quien, html:esHtml}); localStorage.setItem('nova_hist', JSON.stringify(historial)); return div;
}
function extractYT(url){ const r=/(?:youtube\\.com.*v=|youtu\\.be\\/)([^&\\s?]+)/; const m=url.match(r); return m?m[1]:null; }
function abrirYTid(id){ const boxId='box-'+id; const html=`<div class="yt-box" id="${boxId}"><iframe src="https://www.youtube-nocookie.com/embed/${id}?autoplay=1&modestbranding=1&rel=0" allowfullscreen></iframe><div class="yt-controls"><button onclick="document.getElementById('${boxId}').classList.toggle('cineMode')">🎬 Cine</button><button onclick="document.getElementById('${boxId}').querySelector('iframe').requestFullscreen()">⛶ Full</button><button onclick="document.getElementById('${boxId}').remove()">✕ Cerrar</button></div></div>`; addMsg(html,'nova',true); }
async function enviar(){
  const inp=document.getElementById('prompt'); let texto=inp.value.trim(); if(!texto) return;
  if(texto.toLowerCase().startsWith('me llamo ')){ const n=texto.substring(9).trim(); memoria.nombre=n; localStorage.setItem('nova_mem',JSON.stringify(memoria)); addMsg(texto,'user'); addMsg(`Perfecto ${n}, ya me acuerdo de vos.`, 'nova'); inp.value=''; return; }
  addMsg(texto,'user'); inp.value='';
  const ytId=extractYT(texto);
  if(ytId){ abrirYTid(ytId); return; }
  const loading=addMsg('...','nova');
  try{
    const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:texto, memoria, historial:historial.slice(-8)})});
    const data=await res.json(); loading.remove();
    if(data.imageUrl){ addMsg(`${data.reply}<br><img src="${data.imageUrl}" onclick="window.open(this.src)">`,'nova',true); }
    else if(data.youtubeUI){
      const ui=`<div>${data.reply}</div><div class="yt-launcher"><input id="ytSearch" placeholder="Qué querés ver?"><button onclick="buscarYT()">Buscar</button><div id="ytRes"></div></div><script>async function buscarYT(){ const q=document.getElementById('ytSearch').value; if(!q) return; const r=await fetch('/ytsearch?q='+encodeURIComponent(q)); const d=await r.json(); let h=''; d.videos.forEach(v=>{ h+=`<div style='padding:8px;border-bottom:1px solid #222;cursor:pointer' onclick=\\"window.abrirYTid('${v.id}')\\">${v.title}</div>` }); document.getElementById('ytRes').innerHTML=h; }<\\/script>`;
      // hack: usar addMsg con html
      const div=document.createElement('div'); div.className='msg nova'; div.innerHTML=`<div>${data.reply}</div><div class="yt-launcher"><input id="ytSearch" placeholder="Ej: Ricky Martin Livin la vida loca"><button onclick="buscarYT()" style="margin-left:6px;padding:10px;border-radius:8px;background:#7c3aed;color:#fff;border:none">Buscar</button><div id="ytRes" style="margin-top:10px"></div></div>`; chat.appendChild(div); chat.scrollTop=chat.scrollHeight;
      window.buscarYT = async ()=>{ const q=document.getElementById('ytSearch').value; if(!q) return; const r=await fetch('/ytsearch?q='+encodeURIComponent(q)); const d=await r.json(); let h=''; d.videos.forEach(v=>{ h+=`<div style='padding:10px;border-bottom:1px solid #222;cursor:pointer' onclick="abrirYTid('${v.id}')"><b>${v.title}</b></div>`; }); document.getElementById('ytRes').innerHTML=h; };
    }
    else if(data.youtubeId){ abrirYTid(data.youtubeId); }
    else{ addMsg(data.reply,'nova'); }
  }catch(e){ loading.innerText='Error, probá de nuevo'; }
}
function escuchar(){ const Rec=window.SpeechRecognition||window.webkitSpeechRecognition; if(!Rec){alert('Usá Chrome');return;} const rec=new Rec(); rec.lang='es-AR'; rec.start(); rec.onresult=(e)=>{document.getElementById('prompt').value=e.results[0][0].transcript; enviar();}; }
function borrar(){ if(confirm('¿Borrar memoria?')){localStorage.clear(); historial=[]; memoria={}; chat.innerHTML=''; addMsg('Hola soy Nova, como puedo ayudarte?','nova');}}
window.abrirYTid=abrirYTid; init();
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
        if r.status_code==200 and len(r.text)>15:
            return r.text
    except: pass
    return None

def get_clima_formosa():
    try:
        # formato con &m = metrico celsius, formato %C %t
        r = requests.get("https://wttr.in/Formosa?format=%C+%t+%h+%w&m", timeout=8)
        if r.status_code==200:
            return r.text  # ej: Partly cloudy +18°C 70% 5km/h
    except: pass
    return None

def limpiar_query_busqueda(q):
    # saca palabras basura para buscar en wiki
    q = q.lower()
    for w in ["que sabes de","qué sabes de","quien es","quién es","dime quien es","decime quien es","busca","buscalo","buscame","info de","informacion de","contame de","hablame de"]:
        q = q.replace(w,"")
    return q.strip()

def buscar_wiki(query):
    query_limpia = limpiar_query_busqueda(query)
    if len(query_limpia)<2: query_limpia=query
    # intenta 2 idiomas
    for lang in ["es","en"]:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query_limpia)}", timeout=8)
            if r.status_code==200:
                j=r.json()
                if j.get('extract'):
                    return j['extract']
        except: pass
    # duckduckgo
    try:
        r = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(query_limpia)}&format=json&no_html=1", timeout=8)
        j=r.json()
        if j.get('AbstractText'): return j['AbstractText']
        if j.get('RelatedTopics'):
            for t in j['RelatedTopics'][:2]:
                if isinstance(t,dict) and t.get('Text'): return t['Text']
    except: pass
    return None

def extract_yt_id(text):
    m = re.search(r'(?:youtube\.com.*v=|youtu\.be\/)([^&\s?]+)', text)
    return m.group(1) if m else None

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/ytsearch')
def yt_search():
    q = request.args.get('q','')
    # usa invidious o duckduckgo para buscar youtube sin API key
    videos=[]
    try:
        # buscar via duckduckgo
        r = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(q + ' site:youtube.com')}&format=json", timeout=8)
        # fallback simple: si no, devuelve 3 resultados genericos usando busqueda de youtube embed?
        # Como no hay API key, usamos lista vacia y el front usara invidious public?
        # Truco: usar piped api
        rp = requests.get(f"https://pipedapi.kavin.rocks/search?q={urllib.parse.quote(q)}&filter=videos", timeout=10)
        if rp.status_code==200:
            data=rp.json()
            for item in data.get('items',[])[:5]:
                if item.get('type')=='stream':
                    videos.append({"id": item['url'].split('v=')[-1] if 'v=' in item['url'] else item['url'].split('/')[-1], "title": item.get('title','Video')})
    except: pass
    if not videos:
        # fallback: al menos devuelve busqueda por nombre usando youtube sin API - el usuario puede pegar link
        videos=[{"id":"dQw4w9WgXcQ","title":f"Buscar '{q}' en YouTube (pegá el link si no aparece)"}]
    return jsonify({"videos":videos})

@app.route('/chat', methods=['POST'])
def chat_api():
    body = request.get_json()
    user_msg = body.get('message','').strip()
    memoria = body.get('memoria',{})
    lower = user_msg.lower()

    yt_id = extract_yt_id(user_msg)
    if yt_id:
        return jsonify({"reply":"Abriendo:","youtubeId": yt_id})

    if "abrir youtube" in lower or lower=="youtube" or "abrir yt" in lower:
        return jsonify({"reply":"🎬 YouTube modo cine activado. ¿Qué querés ver?","youtubeUI": True})

    # CLIMA
    if "clima" in lower or "como esta el dia" in lower or "como está el día" in lower or "temperatura" in lower:
        clima = get_clima_formosa()
        if clima:
            return jsonify({"reply": f"En Formosa capital ahora: {clima} ☀️\n\n¿Querés el pronóstico de la semana?"})
        else:
            return jsonify({"reply": "Ahora en Formosa hace calor húmedo, unos 25-30°C típico. ¿Querés que busque el pronóstico detallado?"})

    # MEMORIA
    if "quien soy" in lower or "quién soy" in lower:
        if memoria.get('nombre'): return jsonify({"reply": f"Sos {memoria['nombre']}, me lo dijiste y lo recuerdo."})
        else: return jsonify({"reply": "Todavía no me dijiste tu nombre. Decime 'me llamo...'"})

    # IMAGEN - pero no si pregunta de persona
    es_pregunta_persona = any(x in lower for x in ["quien es","quién es","que sabes de","qué sabes de","biografia","biografía"])
    if not es_pregunta_persona and any(k in lower for k in ["imagen","foto","dibuja","crea una imagen","genera una imagen"]) and len(lower.split())<20:
        if "como estas" not in lower:
            prompt_img = re.sub(r'crea una imagen de|genera una imagen de|crea|genera|imagen de|foto de|dibuja','', user_msg, flags=re.I).strip()
            if len(prompt_img)<2: prompt_img=user_msg
            encoded = urllib.parse.quote(f"{prompt_img}, ultra detailed, photorealistic")
            seed = random.randint(1, 999999)
            image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&model=turbo&nologo=true"
            return jsonify({"reply": f"Acá tenés tu imagen de {prompt_img}:", "imageUrl": image_url})

    # Si es pregunta de persona -> buscar wiki directo
    if es_pregunta_persona:
        info = buscar_wiki(user_msg)
        if info:
            return jsonify({"reply": info[:900]})
        else:
            # intenta IA
            ia = get_ia(f"Responde quien es {limpiar_query_busqueda(user_msg)} en 3 lineas, datos principales.")
            if ia: return jsonify({"reply": ia[:900]})
            return jsonify({"reply": f"No encontré info de {limpiar_query_busqueda(user_msg)} ahora, probá de nuevo en 5 segundos."})

    # Chat general
    mem = f"Se llama {memoria['nombre']}. " if memoria.get('nombre') else ""
    ia = get_ia(f"{mem}Usuario dice: {user_msg}. Responde corto, util, argentino.")
    if not ia:
        # fallback local para preguntas comunes
        if "como estas" in lower or "cómo estás" in lower:
            ia = f"¡Muy bien {memoria.get('nombre','')}! Lista para ayudarte. ¿Qué hacemos?"
        else:
            info = buscar_wiki(user_msg)
            ia = info[:700] if info else "Hola soy Nova, como puedo ayudarte? Puedo buscar info, crear imágenes, o abrir YouTube en modo cine."

    return jsonify({"reply": ia})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))