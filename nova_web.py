import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests
app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0}
.tools{display:flex;gap:6px;overflow-x:auto;padding:8px;background:#15102a}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:20px}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:94%;padding:12px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}.bot{background:#252040}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe,.video-wrap video{width:100%;height:100%;border:none}
.netflix-card{position:relative;width:100%;height:210px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #3a2d70}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.95) 10%, rgba(0,0,0,0.3) 60%, transparent 90%)}
.netflix-play{position:absolute;left:50%;top:46%;transform:translate(-50%,-50%);width:62px;height:62px;background:rgba(124,58,237,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:30px;border:2px solid white}
.netflix-info{position:absolute;bottom:0;left:0;right:0;padding:12px}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
.img-msg{width:100%;border-radius:12px;margin-top:8px}
</style></head><body>
<div class="header"><b>NOVA V30 NETFLIX</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools">
<button class="tool-btn" onclick="setTool('foco')">Foco HD</button>
<button class="tool-btn" onclick="setTool('youtube')">YouTube</button>
<button class="tool-btn" onclick="setTool('video')">Mi Video</button>
<button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button>
</div>
<div id="chat" class="chat"></div>
<div class="bar">
<input type="file" id="file" accept="image/*,video/*" style="display:none" onchange="subirArchivo(this)">
<button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none">Foto</button>
<input id="txt" type="text" placeholder="Buscar Vegetta..." onkeydown="if(event.key==='Enter')enviar()">
<button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 14px;border:none">></button>
</div>
<script>
let archivoBase64=null, tipoArchivo=null, modo='auto';
function setTool(t){ modo=t; addMsg('Modo '+t,'bot'); }
function subirArchivo(input){ const f=input.files[0]; if(!f)return; tipoArchivo=f.type; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg(f.type.startsWith('video')?'Video cargado':'Foto cargada','user',null,null,f.type.startsWith('video')?null:e.target.result,f.type.startsWith('video')?e.target.result:null); }; r.readAsDataURL(f); }
function addMsg(text,who,videoId=null,videos=null,img=null,videoSrc=null){
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){ const wrap=document.createElement('div'); wrap.className='video-wrap'; wrap.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'?cc_load_policy=1&hl=es&modestbranding=1&rel=0" allowfullscreen></iframe>'; d.appendChild(wrap); }
  if(videos){ videos.forEach(v=>{ const card=document.createElement('div'); card.className='netflix-card'; card.innerHTML='<img src="https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div><div class="netflix-info"><div style="font-weight:bold">'+v.id+'</div><div style="font-size:11px;opacity:0.7">Toca para reproducir</div></div>'; card.onclick=()=>addMsg('Reproduciendo: '+v.id,'bot',v.id); d.appendChild(card); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.className='img-msg'; d.appendChild(im); }
  if(videoSrc){ const wrap=document.createElement('div'); wrap.className='video-wrap'; const vid=document.createElement('video'); vid.controls=true; vid.src=videoSrc; wrap.appendChild(vid); d.appendChild(wrap); }
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight); localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return;
  addMsg(t||'Procesar','user',null,null,archivoBase64 && !tipoArchivo?.startsWith('video')?archivoBase64:null,null,archivoBase64 && tipoArchivo?.startsWith('video')?archivoBase64:null);
  document.getElementById('txt').value=''; let endpoint='/api/generate';
  if(t.includes('youtube.com')||t.includes('youtu.be')||modo==='youtube'||t.toLowerCase().includes('vegetta')) endpoint='/api/youtube';
  else if(modo==='foco') endpoint='/api/foco';
  if(archivoBase64 && tipoArchivo?.startsWith('video')){ archivoBase64=null; return; }
  const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:archivoBase64})});
  const data=await r.json(); addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null,null); archivoBase64=null; modo='auto';
}
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script></body></html>
"""
def buscar_youtube(query):
    try:
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'\"videoId\":\"([A-Za-z0-9_-]{11})\"', r.text)
        uniq=[]; seen=set()
        for i in ids:
            if i not in seen:
                seen.add(i); uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i} for i in uniq]
    except: return []

@app.route("/")
def index(): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d=request.json; p=d.get("prompt","vikingo")
    try:
        url=f"https://image.pollinations.ai/prompt/{requests.utils.quote(p+', cinematic')}?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            b64=f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
            return jsonify({"text":f"Creado: {p}","image":b64})
    except: pass
    return jsonify({"text":f"Creado: {p}","image":None})

@app.route("/api/foco", methods=["POST"])
def foco():
    d=request.json; b64=d.get("image")
    if not b64: return jsonify({"text":"Subi foto"})
    try:
        from PIL import Image, ImageFilter
        data=b64.split(",")[1]
        img=Image.open(io.BytesIO(base64.b64decode(data)))
        img=img.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))
        buf=io.BytesIO(); img.save(buf,format='JPEG', quality=95)
        return jsonify({"text":"Foco HD mejorado","image":f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"})
    except:
        return jsonify({"text":"Foco HD (sin Pillow, original)","image":b64})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d=request.json; prompt=d.get("prompt","")
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m: return jsonify({"text":f"Reproduciendo: {m.group(1)}","videoId":m.group(1)})
    if prompt.strip()!="":
        res=buscar_youtube(prompt)
        if res: return jsonify({"text":f"{len(res)} resultados - Estilo Netflix","videos":res})
    return jsonify({"text":"Escribi que buscar"})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))