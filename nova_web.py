import os, random, re
from flask import Flask, request, jsonify, render_template_string
import requests
app = Flask(__name__)

DOG = "https://i.imgur.com/8Km9tLL.jpg"

HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova</title>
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
.cine-top{height:90px;background:black;display:flex;align-items:center;justify-content:center}
.bulb-off{width:78px;height:78px;border:3px solid #444;background:#111;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:38px;filter:grayscale(1) brightness(0.6)}
.bulb-on{width:78px;height:78px;border:3px solid yellow;background:#222;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:38px;box-shadow:0 0 30px yellow}
.cine-video-wrap{width:100%;aspect-ratio:16/9;background:black}
.cine-video-wrap iframe{width:100%;height:100%;border:none}
.cine-info{padding:14px;background:#050008;text-align:center}
.dog-box{margin-top:16px;border:2px solid #7c3aed;border-radius:18px;overflow:hidden}
.dog-box img{width:100%;display:block}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style></head><body>
<div class="header"><b>NOVA V33</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay">
<div class="cine-top"><div id="bulb" class="bulb-off" onclick="bulbClick()">💡</div></div>
<div class="cine-video-wrap" id="cinePlayer"></div>
<div class="cine-info">
<div style="color:#00e5ff;font-weight:bold;margin-bottom:10px" id="cineTitle">video</div>
<button style="width:200px;padding:10px;border-radius:20px;border:2px solid #00e5ff;background:#00a6ff;color:white;margin:6px auto;display:block" onclick="closeCine()">CINE</button>
<button style="width:200px;padding:10px;border-radius:20px;border:2px solid #00e5ff;background:#ff0a5c;color:white;margin:6px auto;display:block" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">LLENO</button>
<div class="dog-box"><img id="dogImg" src=""></div>
<div style="color:#7c3aed;margin-top:8px;font-size:11px">Toca el foco apagado para prender y salir</div>
</div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none">📷</button><input id="txt" type="text" placeholder="Buscar..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let archivoBase64=null, modo='youtube';
function setTool(t){ modo=t; }
function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; }; r.readAsDataURL(f); }
function openCine(id,title){
  document.getElementById('cineTitle').innerText=title||'video';
  document.getElementById('dogImg').src="__DOG__";
  document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1" allowfullscreen></iframe>';
  document.getElementById('bulb').className='bulb-off';
  document.getElementById('cinemaOverlay').style.display='block';
}
function bulbClick(){
  document.getElementById('bulb').className='bulb-on';
  setTimeout(()=>{ closeCine(); }, 300);
}
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; }
function addMsg(text,who,videoId=null,videos=null){
  const d=document.createElement('div'); d.className='msg '+who; d.innerText=text;
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; w.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'"></iframe>'; d.appendChild(w); const b=document.createElement('button'); b.className='mini-btn'; b.innerText='CINE'; b.onclick=()=>openCine(videoId,text); d.appendChild(b); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='