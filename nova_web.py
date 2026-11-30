import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests
from google import genai
app = Flask(__name__)
HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova V32</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:8px;padding:8px;background:#15102a}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:8px 16px;border-radius:20px}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:96%;padding:10px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}.bot{background:#252040}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe{width:100%;height:100%;border:none}
.mini-btn{background:#1f1a3a;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:10px}
.netflix-card{position:relative;width:100%;height:230px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #3a2d70}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.8), transparent)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:68px;height:68px;background:rgba(124,58,237,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:32px;border:3px solid white}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:black;z-index:9999;overflow-y:auto}
.cine-top{height:80px;background:black;display:flex;align-items:center;justify-content:center}
.bulb-btn{width:70px;height:70px;background:#111;border:3px solid #555;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;opacity:0.45;box-shadow:none;cursor:pointer;transition:all 0.2s ease}
.bulb-btn.encendido{border-color:yellow;opacity:1;box-shadow:0 0 20px yellow}
.cine-video-wrap{width:100%;aspect-ratio:16/9;background:black}
.cine-video-wrap iframe{width:100%;height:100%;border:none}
.cine-info{padding:14px;background:#050008}
.cine-title{color:#00e5ff;font-weight:bold;font-size:18px;margin-bottom:12px;text-transform:lowercase}
.cine-btn{width:200px;padding:10px;border-radius:20px;border:2px solid #00e5ff;font-weight:bold;margin-bottom:10px;display:block;text-align:center;cursor:pointer}
.cine-btn-blue{background:#00a6ff;color:white;box-shadow:0 0 10px #00e5ff}
.cine-btn-pink{background:#ff0a5c;color:white;box-shadow:0 0 10px #00e5ff}
.cine-box{margin-top:14px;padding:16px;border-radius:16px;background:linear-gradient(135deg,#140c29,#091926);border:2px solid #00e5ff;box-shadow:0 0 12px rgba(0,229,255,0.35)}
.cine-box-tag{font-size:12px;font-weight:bold;letter-spacing:1px;color:#00e5ff;margin-bottom:6px}
.cine-box-sub{font-size:14px;color:#e2e8f0}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style></head><body>
<div class="header"><b>NOVA V32</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay"><div class="cine-top"><div class="bulb-btn" id="bulbBtn" onclick="prenderYSalir()">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div><div class="cine-info"><div class="cine-title" id="cineTitle">pete vs vengadores</div><div class="cine-btn cine-btn-blue">🎬 CINE</div><div class="cine-btn cine-btn-pink" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">⛶ LLENO</div><div class="cine-box"><div class="cine-box-tag">⚡ MODO CINE ACTIVO</div><div class="cine-box-sub" id="cineSub">Toca la bombilla arriba para volver al chat.</div></div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none">📷</button><input id="txt" type="text" placeholder="Buscar..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let archivoBase64=null, modo='youtube';
function setTool(t){ modo=t; addMsg('Modo '+t,'bot'); }
function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg('Foto cargada','user',null,null,e.target.result); }; r.readAsDataURL(f); }
function openCine(id,title){ document.getElementById('bulbBtn').classList.remove('encendido'); document.getElementById('cineTitle').innerText=title||'pete vs vengadores'; document.getElementById('cineSub').innerText='Reproduciendo: '+(title||'pete vs vengadores'); document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&hl=es&modestbranding=1&rel=0" allowfullscreen></iframe>'; document.getElementById('cinemaOverlay').style.display='block'; document.body.style.overflow='hidden'; }
function prenderYSalir(){ document.getElementById('bulbBtn').classList.add('encendido'); setTimeout(closeCine, 220); }
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.body.style.overflow='auto'; }
function addMsg(text,who,videoId=null,videos=null,img=null){
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; w.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'?hl=es&modestbranding=1&rel=0"></iframe>'; d.appendChild(w); const a=document.createElement('div'); a.style.display='flex'; a.style.gap='8px'; a.style.marginTop='8px'; a.innerHTML='<button class="mini-btn" onclick="openCine(\\''+videoId+'\\',\\''+text.replace(/'/g,'')+'\\')">🎬 CINE</button><button class="mini-btn" onclick="this.closest(\\'.msg\\').querySelector(\\'.video-wrap\\').requestFullscreen()">⛶ LLENO</button>'; d.appendChild(a); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>'; c.onclick=()=>openCine(v.id, v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight); localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
async function enviar(){ let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return; addMsg(t||'Generar','user',null,null,archivoBase64); document.getElementById('txt').value=''; let e=modo==='vikingo'?'/api/generate':(modo==='chat'?'/api/chat':'/api/youtube'); const r=await fetch(e,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:archivoBase64})}); const data=await r.json(); addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null); archivoBase64=null; }
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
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
    except: return []
@app.route("/")
def index(): return render_template_string(HTML)
@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.json; p=d.get("prompt","vikingo")
    try:
        url=f"https://image.pollinations.ai/prompt/{requests.utils.quote(p+', viking cinematic')}?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            b64=f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
            return jsonify({"text":f"Vikingo: {p}","image":b64})
    except: pass
    return jsonify({"text":f"Vikingo: {p}","image":None})
@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.json; prompt=d.get("prompt","")
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m: return jsonify({"text":"Reproduciendo","videoId":m.group(1)})
    if prompt.strip()!="":
        res=buscar_youtube(prompt)
        if res: return jsonify({"text":f"{len(res)} videos","videos":res})
    return jsonify({"text":"Escribi que buscar"})
@app.route("/api/chat", methods=["POST"])
def chat():
    p=request.json.get("prompt","").strip()
    if not p: return jsonify({"text":"Escribi algo para charlar"})
    ultimo=""
    try:
        client=genai.Client(http_options={"api_version":"v1beta"})  # lee GEMINI_API_KEY de Render
    except Exception as ex:
        return jsonify({"text":"Error con la clave: "+str(ex)})
    for m in ["gemini-flash-latest","gemini-3.5-flash","gemini-2.5-flash"]:
        try:
            r=client.models.generate_content(
                model=m,
                contents="Eres Nova, una asistente amigable. Responde en español y de forma breve. "+p,
            )
            return jsonify({"text":r.text})
        except Exception as ex:
            ultimo=str(ex)
    return jsonify({"text":"Error: "+ultimo})
if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
