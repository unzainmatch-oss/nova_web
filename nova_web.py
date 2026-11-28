import os
import re
import random
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

DOG = "https://i.imgur.com/8Km9tLL.jpg"

HTML = """
<!DOCTYPE html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova V33</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;display:flex;justify-content:space-between;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:8px;padding:8px;background:#15102a}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:8px 16px;border-radius:20px}
.chat{padding:10px;padding-bottom:120px}
.msg{max-width:96%;padding:10px;border-radius:12px;margin:8px 0;background:#252040}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:8px}
.video-wrap iframe{width:100%;height:100%;border:none}
.mini-btn{background:#1f1a3a;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:10px;margin-top:6px}
.netflix-card{position:relative;width:100%;height:210px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:10px;border:1px solid #3a2d70}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.8), transparent)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:60px;height:60px;background:rgba(124,58,237,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:28px;border:2px solid white}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:black;z-index:9999;overflow-y:auto}
.cine-top{height:90px;display:flex;align-items:center;justify-content:center;background:black}
.bulb-off{width:74px;height:74px;border:3px solid #444;background:#111;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:34px;filter:grayscale(1) brightness(0.6);cursor:pointer;transition:0.3s}
.bulb-on{width:74px;height:74px;border:3px solid yellow;background:#222;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:34px;box-shadow:0 0 30px yellow;cursor:pointer;transition:0.3s}
.dog-box{margin-top:14px;border:2px solid #7c3aed;border-radius:18px;overflow:hidden}
.dog-box img{width:100%;display:block}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style></head><body>
<div class="header"><b>NOVA V33 PERRO</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay">
<div class="cine-top"><div id="bulb" class="bulb-off" onclick="bulbClick()">💡</div></div>
<div id="cinePlayer" style="width:100%;aspect-ratio:16/9;background:black"></div>
<div style="padding:14px;text-align:center;background:#050008">
<div id="cineTitle" style="color:#00e5ff;font-weight:bold;margin-bottom:10px">pete vs vengadores</div>
<button style="width:200px;padding:10px;border-radius:20px;border:2px solid #00e5ff;background:#00a6ff;color:white;margin:6px auto;display:block" onclick="closeCine()">CINE</button>
<button style="width:200px;padding:10px;border-radius:20px;border:2px solid #00e5ff;background:#ff0a5c;color:white;margin:6px auto;display:block" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">LLENO</button>
<div class="dog-box"><img id="dogImg" src="__DOG__"></div>
<div style="font-size:11px;color:#7c3aed;margin-top:8px">Toca el foco apagado para prender y salir</div>
</div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none"><button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none">📷</button><input id="txt" type="text" placeholder="Buscar God of War..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let modo='youtube';
function setTool(t){ modo=t; }
function openCine(id,title){
  document.getElementById('cineTitle').innerText=title||'video';
  document.getElementById('dogImg').src="__DOG__";
  document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1" allowfullscreen></iframe>';
  document.getElementById('bulb').className='bulb-off';
  document.getElementById('cinemaOverlay').style.display='block';
  document.body.style.overflow='hidden';
}
function bulbClick(){
  document.getElementById('bulb').className='bulb-on';
  setTimeout(function(){ closeCine(); }, 350);
}
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.body.style.overflow='auto'; }
function addMsg(text,who,videoId=null,videos=null,img=null){
  var d=document.createElement('div'); d.className='msg '+who; d.innerText=text;
  if(videoId){
    var w=document.createElement('div'); w.className='video-wrap'; w.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'"></iframe>'; d.appendChild(w);
    var b=document.createElement('button'); b.className='mini-btn'; b.innerText='CINE'; b.onclick=function(){ openCine(videoId,text); }; d.appendChild(b);
  }
  if(videos){
    videos.forEach(function(v){
      var c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>'; c.onclick=function(){ openCine(v.id,v.title); }; d.appendChild(c);
    });
  }
  if(img){
    var im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im);
  }
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
}
async function enviar(){
  var t=document.getElementById('txt').value.trim(); if(!t)return;
  addMsg(t,'user'); document.getElementById('txt').value='';
  var e=modo==='vikingo'?'/api/generate':'/api/youtube';
  var r=await fetch(e,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t})});
  var data=await r.json(); addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null);
}
</script></body></html>
"""

def buscar_youtube(q):
    try:
        url = "https://www.youtube.com/results?search_query=" + requests.utils.quote(q)
        r = requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        uniq = []
        seen = set()
        for i in ids:
            if i not in seen:
                seen.add(i)
                uniq.append(i)
            if len(uniq) >= 8:
                break
        return [{"id":x, "title":q} for x in uniq]
    except:
        return []

@app.route("/")
def index():
    return render_template_string(HTML.replace("__DOG__", DOG))

@app.route("/api/generate", methods=["POST"])
def gen():
    d = request.json
    p = d.get("prompt","vikingo")
    try:
        q = requests.utils.quote(p + ", viking warrior cinematic ultra detailed")
        url = "https://image.pollinations.ai/prompt/" + q + "?width=768&height=1024&nologo=true&seed=" + str(random.randint(1,999999))
        r = requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code == 200 and len(r.content) > 5000:
            import base64
            b64 = "data:image/jpeg;base64," + base64.b64encode(r.content).decode()
            return jsonify({"text":"Vikingo: " + p, "image":b64})
    except:
        pass
    return jsonify({"text":"Vikingo: " + p, "image":None})

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d = request.json
    prompt = d.get("prompt","")
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        return jsonify({"text":"Reproduciendo", "videoId":m.group(1)})
    if prompt.strip() != "":
        res = buscar_youtube(prompt)
        if res:
            return jsonify({"text": str(len(res)) + " videos", "videos":res})
    return jsonify({"text":"Escribi que buscar"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))