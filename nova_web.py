import os
import base64
import random
import re
import secrets
import hmac
import hashlib
import time
from flask import Flask, request, jsonify, render_template_string
import requests
from google import genai
from google.genai import types

app = Flask(__name__)

HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova V32</title>
<style>
body{background:#000;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#0a0003;border-bottom:2px solid #ff1133;box-shadow:0 0 14px rgba(255,17,51,0.6);position:sticky;top:0;z-index:10}
.header b{color:#ff1133;text-shadow:0 0 8px #ff1133}
.tools{display:flex;gap:8px;padding:8px;background:#050001}
.tool-btn{background:#140004;border:1px solid #ff1133;color:white;padding:8px 16px;border-radius:20px;box-shadow:0 0 6px rgba(255,17,51,0.5);cursor:pointer}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:96%;padding:10px;border-radius:16px;margin:8px 0;white-space:pre-wrap;word-wrap:break-word}
.user{background:#ff1133;margin-left:auto;box-shadow:0 0 10px rgba(255,17,51,0.6)}
.bot{background:#1a0006;border:1px solid #5c0014}
.thinking{color:#ff4d6a;text-shadow:0 0 8px #ff1133;border:1px solid #ff1133;animation:pulso 1.2s ease-in-out infinite}
.dots::after{content:'';animation:puntos 1.2s steps(4,end) infinite}
@keyframes puntos{0%{content:''}25%{content:'.'}50%{content:'..'}75%{content:'...'}100%{content:''}}
@keyframes pulso{0%,100%{box-shadow:0 0 4px rgba(255,17,51,0.3)}50%{box-shadow:0 0 16px rgba(255,17,51,0.9)}}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe{width:100%;height:100%;border:none}
.mini-btn{background:#140004;border:1px solid #ff1133;color:white;padding:6px 12px;border-radius:10px;cursor:pointer}
.netflix-card{position:relative;width:100%;height:230px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #ff1133;box-shadow:0 0 10px rgba(255,17,51,0.5)}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.8), transparent)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:68px;height:68px;background:rgba(255,17,51,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:32px;border:3px solid white}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:black;z-index:9999;overflow-y:auto}
.cine-top{height:80px;background:black;display:flex;align-items:center;justify-content:center}
.bulb-btn{width:70px;height:70px;background:#111;border:3px solid #555;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;opacity:0.45;box-shadow:none;cursor:pointer;transition:all 0.2s ease}
.bulb-btn.encendido{border-color:yellow;opacity:1;box-shadow:0 0 20px yellow}
.cine-video-wrap{width:100%;aspect-ratio:16/9;background:black}
.cine-video-wrap iframe{width:100%;height:100%;border:none}
.cine-info{padding:14px;background:#050001}
.cine-title{color:#ff1133;font-weight:bold;font-size:18px;margin-bottom:12px;text-transform:lowercase;text-shadow:0 0 8px #ff1133}
.cine-btn{width:200px;padding:10px;border-radius:20px;border:2px solid #ff1133;font-weight:bold;margin-bottom:10px;display:block;text-align:center;cursor:pointer}
.cine-btn-blue{background:#ff1133;color:white;box-shadow:0 0 10px #ff1133}
.cine-btn-pink{background:#7a0016;color:white;box-shadow:0 0 10px #ff1133}
.cine-box{margin-top:14px;padding:16px;border-radius:16px;background:linear-gradient(135deg,#1a0006,#000);border:2px solid #ff1133;box-shadow:0 0 12px rgba(255,17,51,0.45)}
.cine-box-tag{font-size:12px;font-weight:bold;letter-spacing:1px;color:#ff1133;margin-bottom:6px}
.cine-box-sub{font-size:14px;color:#e2e8f0}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#000;border-top:2px solid #ff1133;box-shadow:0 0 14px rgba(255,17,51,0.5)}
input[type=text]{flex:1;background:#140004;border:2px solid #ff1133;border-radius:12px;padding:10px;color:white}
.time{font-size:11px;opacity:.7;text-align:right;margin-top:4px}
</style></head><body>
<div class="header"><b>NOVA V32</b><button style="background:#ff1133;border:none;padding:8px 14px;border-radius:12px;color:white;cursor:pointer" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay"><div class="cine-top"><div class="bulb-btn" id="bulbBtn" onclick="prenderYSalir()">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div><div class="cine-info"><div class="cine-title" id="cineTitle">pete vs vengadores</div><div class="cine-btn cine-btn-blue">🎬 CINE</div><div class="cine-btn cine-btn-pink" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">⛶ LLENO</div><div class="cine-box"><div class="cine-box-tag">⚡ MODO CINE ACTIVO</div><div class="cine-box-sub" id="cineSub">Toca la bombilla arriba para volver al chat.</div></div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#ff1133;color:white;border-radius:12px;padding:10px 14px;border:none;cursor:pointer">📷</button><input id="txt" type="text" placeholder="Buscar..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#ff1133;color:white;border-radius:12px;padding:10px 16px;border:none;cursor:pointer">></button></div>
<script>
let archivoBase64=null, modo='youtube', historial=[];
try{ historial=JSON.parse(localStorage.getItem('hist')||'[]'); }catch(e){ historial=[]; }
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function setTool(t){ modo=t; addMsg('Modo '+t,'bot',null,null,null,null,false); }
function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg('Foto cargada','user',null,null,e.target.result); }; r.readAsDataURL(f); }
function openCine(id,title){ document.getElementById('bulbBtn').classList.remove('encendido'); document.getElementById('cineTitle').innerText=title||'pete vs vengadores'; document.getElementById('cineSub').innerText='Reproduciendo: '+(title||'pete vs vengadores'); document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&hl=es&modestbranding=1&rel=0" allowfullscreen></iframe>'; document.getElementById('cinemaOverlay').style.display='block'; document.body.style.overflow='hidden'; }
function prenderYSalir(){ document.getElementById('bulbBtn').classList.add('encendido'); setTimeout(closeCine, 220); }
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.body.style.overflow='auto'; }
function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true){
  ts=ts||Date.now();
  const d=document.createElement('div'); d.className='msg '+who;
  const p=document.createElement('div'); p.innerText=text||''; d.appendChild(p);
  if(videoId){
    const w=document.createElement('div'); w.className='video-wrap';
    w.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'?hl=es&modestbranding=1&rel=0"></iframe>';
    d.appendChild(w);
    const a=document.createElement('div'); a.style.display='flex'; a.style.gap='8px'; a.style.marginTop='8px';
    const bCine=document.createElement('button'); bCine.className='mini-btn'; bCine.innerText='🎬 CINE';
    bCine.onclick=()=>openCine(videoId, text);
    const bFull=document.createElement('button'); bFull.className='mini-btn'; bFull.innerText='⛶ LLENO';
    bFull.onclick=()=>w.requestFullscreen && w.requestFullscreen();
    a.appendChild(bCine); a.appendChild(bFull); d.appendChild(a);
  }
  if(videos){
    videos.forEach(v=>{
      const c=document.createElement('div'); c.className='netflix-card';
      c.innerHTML='<img src="https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>';
      c.onclick=()=>openCine(v.id, v.title); d.appendChild(c);
    });
  }
  if(img){
    const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px';
    d.appendChild(im);
  }
  const hh=document.createElement('div'); hh.className='time'; hh.innerText=hora(ts); d.appendChild(hh);
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
  if(persistir){ mensajes.push({text:text,who:who,videoId:videoId,videos:videos,hasImg:!!img,ts:ts}); guardar(); }
}
async function enviar(){
  let t=document.getElementById('txt').value.trim();
  const imgActual=archivoBase64;
  if(!t && !imgActual)return;
  let headers={'Content-Type':'application/json'};
  if(modo==='chat'){
    let k=(localStorage.getItem('novakey')||'').trim();
    if(!k){
      k=(window.prompt('Pega tu clave Nova (empieza con nova-)')||'').trim();
      if(!k){ addMsg('Para chatear necesitas una clave Nova.','bot'); return; }
      localStorage.setItem('novakey',k);
    }
    headers['x-api-key']=k;
  }
  addMsg(t||(imgActual?'Analizar imagen':'Generar'),'user',null,null,imgActual);
  document.getElementById('txt').value='';
  archivoBase64=null;
  document.getElementById('file').value='';

  let e=modo==='vikingo'?'/api/generate':(modo==='chat'?'/api/chat':'/api/youtube');
  const th=document.createElement('div'); th.className='msg bot thinking'; th.innerHTML='Nova está pensando<span class="dots"></span>';
  document.getElementById('chat').appendChild(th); window.scrollTo(0,document.body.scrollHeight);
  try{
    const r=await fetch(e,{
      method:'POST',
      headers:headers,
      body:JSON.stringify({prompt:t,image:imgActual,history:(modo==='chat'?historial:[])})
    });
    const data=await r.json();
    th.remove();
    if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text||'Sin respuesta','bot',data.videoId||null,data.videos||null,data.image||null);
    if(modo==='chat' && r.ok && data.text && !data.text.startsWith('Error')){
      historial.push({role:'user',text:t||'[Imagen adjunta]'},{role:'model',text:data.text});
      historial=historial.slice(-20);
      localStorage.setItem('hist',JSON.stringify(historial));
    }
  }catch(err){
    th.remove();
    addMsg('El servidor está despertando o tardó mucho. Espera unos segundos y vuelve a intentar.','bot');
  }
}
window.onload=()=>{
  try{ localStorage.removeItem('chat'); }catch(e){}
  mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?'  📷 (imagen)':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false));
};
</script></body></html>
"""

def buscar_youtube(q):
    try:
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(q)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        uniq=[]; s=set()
        for i in ids:
            if i not in s:
                s.add(i); uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i,"title":q} for i in uniq]
    except:
        return []

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.get_json(silent=True) or {}
    p=d.get("prompt","vikingo")
    try:
        url=f"https://image.pollinations.ai/prompt/{requests.utils.quote(p+', viking cinematic')}?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            b64=f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
            return jsonify({"text":f"Vikingo: {p}","image":b64})
    except:
        pass
    return jsonify({"text":f"Vikingo: {p}","image":None})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.get_json(silent=True) or {}
    prompt=d.get("prompt","")
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        return jsonify({"text":"Reproduciendo","videoId":m.group(1)})
    if prompt.strip()!="":
        res=buscar_youtube(prompt)
        if res:
            return jsonify({"text":f"{len(res)} videos","videos":res})
    return jsonify({"text":"Escribi que buscar"})

SECRET=os.environ.get("NOVA_SECRET","")
ADMIN=os.environ.get("ADMIN_KEY","")
REVOCADAS=set(x.strip() for x in os.environ.get("REVOKED_KEYS","").split(",") if x.strip())
USOS={}

def _firmar(idk):
    return hmac.new(SECRET.encode(), idk.encode(), hashlib.sha256).hexdigest()[:20]

def crear_key(nombre):
    nombre=re.sub(r"[^a-z0-9]","",str(nombre).lower())[:12] or "user"
    idk=nombre+"-"+secrets.token_hex(4)
    return "nova-"+idk+"-"+_firmar(idk)

def key_valida(k):
    if not SECRET or not k or not k.startswith("nova-"):
        return None
    partes=k[5:].split("-")
    if len(partes)!=3:
        return None
    idk=partes[0]+"-"+partes[1]
    if not hmac.compare_digest(partes[2].encode(), _firmar(idk).encode()):
        return None
    if idk in REVOCADAS:
        return None
    return idk

def limite(idk, maxn=12, ventana=60):
    ahora=time.time()
    lst=[t for t in USOS.get(idk,[]) if ahora-t<ventana]
    if len(lst)>=maxn:
        USOS[idk]=lst
        return False
    lst.append(ahora)
    USOS[idk]=lst
    return True

@app.route("/admin/nueva-key")
def nueva_key():
    if not ADMIN or not SECRET:
        return jsonify({"error":"Falta configurar ADMIN_KEY y NOVA_SECRET en Render"}),500
    if not hmac.compare_digest(request.args.get("admin","").encode(), ADMIN.encode()):
        return jsonify({"error":"no autorizado"}),403
    k=crear_key(request.args.get("nombre","user"))
    return jsonify({"key":k,"id":k[5:].rsplit("-",1)[0],"nota":"Guarda esta clave. Para revocarla, agrega su id a REVOKED_KEYS en Render."})

_client=None
def get_client():
    global _client
    if _client is None:
        _client=genai.Client(http_options=types.HttpOptions(api_version="v1beta"))
    return _client

def construir_parte_imagen(data_url):
    if not data_url or not isinstance(data_url, str):
        return None
    match = re.match(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", data_url)
    if not match:
        return None
    mime_type = match.group(1)
    b64_data = match.group(2)
    try:
        img_bytes = base64.b64decode(b64_data, validate=True)
        return types.Part.from_bytes(data=img_bytes, mime_type=mime_type)
    except Exception:
        return None

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        if not SECRET:
            return jsonify({"text":"El servidor no tiene NOVA_SECRET configurado en Render."}),500
        idk=key_valida((request.headers.get("x-api-key") or "").strip())
        if not idk:
            return jsonify({"text":"Clave Nova inválida o faltante. Toca Chat y pega una clave válida."}),401
        if not limite(idk):
            return jsonify({"text":"Vas muy rápido. Espera un momento y vuelve a intentar."}),429

        d=request.get_json(silent=True) or {}
        p=str(d.get("prompt","")).strip()
        img_part=construir_parte_imagen(d.get("image"))

        if not p and not img_part:
            return jsonify({"text":"Escribi algo o adjunta una imagen para charlar"})

        contents=[]
        for h in (d.get("history") or [])[-20:]:
            rol="model" if h.get("role")=="model" else "user"
            txt=str(h.get("text",""))[:2000]
            if txt:
                contents.append({"role":rol,"parts":[{"text":txt}]})

        user_parts=[]
        if img_part:
            user_parts.append(img_part)
        user_parts.append({"text": p if p else "Analiza esta imagen con detalle."})
        contents.append({"role":"user","parts":user_parts})

        instr="Eres Nova, una asistente de inteligencia artificial seria, precisa y analítica. Hablas en español con un tono profesional, claro y sobrio, sin exclamaciones excesivas ni jerga futurista. Razonas con cuidado antes de responder: das respuestas correctas, bien fundamentadas y ordenadas, explicas el porqué cuando ayuda, y si no estás seguro de algo lo dices con honestidad en lugar de inventar. Tu creador se llama Yamil. Tus respuestas son de longitud mediana: completas pero sin relleno. Recuerda lo que se habló antes en la conversación."
        config_simple=types.GenerateContentConfig(system_instruction=instr, max_output_tokens=1024)
        try:
            config=types.GenerateContentConfig(
                system_instruction=instr,
                max_output_tokens=1024,
                thinking_config=types.ThinkingConfig(thinking_level="LOW")
            )
        except Exception:
            config=config_simple

        client=get_client()
        ultimo=""
        inicio=time.time()
        modelos=["gemini-3.5-flash-lite","gemini-3.1-flash-lite","gemini-3.5-flash","gemini-3.8-flash"]

        for m in modelos:
            if time.time()-inicio>18:
                break
            cfgs=(config_simple,) if "lite" in m else (config, config_simple)
            for cfg in cfgs:
                try:
                    r=client.models.generate_content(model=m, contents=contents, config=cfg)
                    return jsonify({"text":r.text or "No pude generar respuesta, intenta de nuevo"})
                except Exception as ex:
                    ultimo=str(ex)
                    if "INVALID_ARGUMENT" in ultimo or "thinking" in ultimo.lower():
                        continue
                    break
            if any(x in ultimo for x in ("UNAVAILABLE","503","RESOURCE_EXHAUSTED","429")):
                if time.time()-inicio<15:
                    time.sleep(1.0)

        print("NOVA chat ultimo error:", ultimo[:300], flush=True)
        u=ultimo.lower()
        if "unavailable" in u or "503" in u:
            return jsonify({"text":"Los servidores de Gemini están muy ocupados ahora. Intenta de nuevo en un minuto."}),503
        if "resource_exhausted" in u or "429" in u:
            return jsonify({"text":"Llegamos al límite gratis de Gemini por ahora. Espera un momento e intenta de nuevo."}),429
        if "deadline" in u or "timed out" in u:
            return jsonify({"text":"Estoy tardando mucho en pensar. Intenta de nuevo en unos segundos."}),504
        return jsonify({"text":"Error: "+ultimo}),500
    except Exception as ex:
        return jsonify({"text":"Error: "+str(ex)}),500

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))