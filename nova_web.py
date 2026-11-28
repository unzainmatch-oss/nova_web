import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests

app = Flask(__name__)

HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova V32</title>
<style>
body{background:#0f0a1f;color:white;font-family:'Segoe UI',Roboto,sans-serif;margin:0}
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

/* --- ESTILO DISEÑO 2: NEÓN CIBER / GLOW ACENTUADO --- */
#cinemaOverlay{
  display:none;
  position:fixed;
  inset:0;
  background:radial-gradient(circle at top, #0b192c 0%, #05070e 75%);
  z-index:9999;
  overflow-y:auto;
  padding:16px;
  box-sizing:border-box;
}
.cine-top{
  display:flex;
  justify-content:space-between;
  align-items:center;
  margin-bottom:14px;
}
.cine-badge{
  font-size:12px;
  font-weight:800;
  letter-spacing:1.5px;
  color:#00f3ff;
  text-shadow:0 0 10px rgba(0,243,255,0.7);
}
.circuit-btn{
  width:46px;
  height:46px;
  background:#07131f;
  border:2px solid #00f3ff;
  border-radius:50%;
  display:flex;
  align-items:center;
  justify-content:center;
  font-size:20px;
  color:#00f3ff;
  box-shadow:0 0 16px rgba(0,243,255,0.6), inset 0 0 8px rgba(0,243,255,0.3);
  cursor:pointer;
}
.cine-video-wrap{
  width:100%;
  aspect-ratio:16/10;
  background:black;
  border-radius:18px;
  overflow:hidden;
  border:2px solid #00f3ff;
  box-shadow:0 0 22px rgba(0,243,255,0.45);
}
.cine-video-wrap iframe{
  width:100%;
  height:100%;
  border:none;
}
.cine-title{
  color:#00f3ff;
  font-weight:800;
  font-size:16px;
  margin:14px 2px 12px 2px;
  text-shadow:0 0 10px rgba(0,243,255,0.4);
  white-space:nowrap;
  overflow:hidden;
  text-overflow:ellipsis;
}
.cine-row{
  display:flex;
  gap:12px;
  margin-bottom:18px;
}
.cine-btn-neon{
  flex:1;
  padding:14px 10px;
  border-radius:16px;
  background:rgba(0, 243, 255, 0.06);
  border:2px solid #00f3ff;
  color:#ffffff;
  font-weight:800;
  font-size:13px;
  letter-spacing:0.8px;
  box-shadow:0 0 16px rgba(0,243,255,0.45), inset 0 0 10px rgba(0,243,255,0.2);
  cursor:pointer;
  display:flex;
  align-items:center;
  justify-content:center;
  gap:8px;
  transition:transform 0.15s ease, box-shadow 0.2s ease;
}
.cine-btn-neon:active{
  transform:scale(0.96);
}
.cine-btn-pink-glow{
  border-color:#d946ef;
  box-shadow:0 0 16px rgba(217,70,239,0.5), inset 0 0 10px rgba(217,70,239,0.25);
}
.cine-img-box{
  width:100%;
  height:250px;
  border-radius:20px;
  overflow:hidden;
  border:2px solid #00f3ff;
  box-shadow:0 0 22px rgba(0,243,255,0.4), 0 0 35px rgba(168,85,247,0.2);
  background:#090d16;
}
.cine-img-box img{
  width:100%;
  height:100%;
  object-fit:cover;
  display:block;
}

.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#0f0a1f;border-top:2px solid #7c3aed}
input[type=text]{flex:1;background:#1e1a36;border:2px solid #7c3aed;border-radius:12px;padding:10px;color:white}
</style></head><body>

<div class="header"><b>NOVA V32</b><button style="background:#7c3aed;border:none;padding:8px 14px;border-radius:12px;color:white" onclick="localStorage.clear();location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button></div>
<div id="chat" class="chat"></div>

<!-- MENÚ DISEÑO 2 -->
<div id="cinemaOverlay">
  <div class="cine-top">
    <div class="cine-badge">⚡ NOW STREAMING</div>
    <button class="circuit-btn" onclick="closeCine()" title="Cerrar">⏻</button>
  </div>

  <div class="cine-video-wrap" id="cinePlayer"></div>
  <div class="cine-title" id="cineTitle">pete vs vengadores</div>

  <div class="cine-row">
    <button class="cine-btn-neon" onclick="toggleTheater()">🎬 CINE</button>
    <button class="cine-btn-neon cine-btn-pink-glow" onclick="document.getElementById('cinePlayer').requestFullscreen()">⛶ LLENO</button>
  </div>

  <div class="cine-img-box">
    <img src="/static/perro.jpg" alt="Perro neón" onerror="this.src='https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?w=800'">
  </div>
</div>

<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#00d0a0;color:black;border-radius:12px;padding:10px 14px;border:none">📷</button><input id="txt" type="text" placeholder="Buscar..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#7c3aed;color:white;border-radius:12px;padding:10px 16px;border:none">></button></div>

<script>
let archivoBase64=null, modo='youtube', theater=false;
function setTool(t){ modo=t; addMsg('Modo '+t,'bot'); }
function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg('Foto cargada','user',null,null,e.target.result); }; r.readAsDataURL(f); }

function toggleTheater(){
  theater = !theater;
  const p = document.getElementById('cinePlayer');
  p.style.aspectRatio = theater ? '4/3' : '16/10';
}

function openCine(id,title){
  document.getElementById('cineTitle').innerText=title||'Reproduciendo';
  document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&hl=es&modestbranding=1&rel=0" allowfullscreen></iframe>';
  document.getElementById('cinemaOverlay').style.display='block';
  document.body.style.overflow='hidden';
}

function closeCine(){
  document.getElementById('cinemaOverlay').style.display='none';
  document.getElementById('cinePlayer').innerHTML='';
  document.body.style.overflow='auto';
}

function addMsg(text,who,videoId=null,videos=null,img=null){
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=text; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; w.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'?hl=es&modestbranding=1&rel=0"></iframe>'; d.appendChild(w); const a=document.createElement('div'); a.style.display='flex'; a.style.gap='8px'; a.style.marginTop='8px'; a.innerHTML='<button class="mini-btn" onclick="openCine(\\''+videoId+'\\',\\''+text.replace(/'/g,'')+'\\')">🎬 CINE</button><button class="mini-btn" onclick="this.closest(\\'.msg\\').querySelector(\\'.video-wrap\\').requestFullscreen()">⛶ LLENO</button>'; d.appendChild(a); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>'; c.onclick=()=>openCine(v.id, v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im); }
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight); localStorage.setItem('chat',document.getElementById('chat').innerHTML);
}

async function enviar(){ let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return; addMsg(t||'Generar','user',null,null,archivoBase64); document.getElementById('txt').value=''; let e=modo==='vikingo'?'/api/generate':'/api/youtube'; const r=await fetch(e,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:t,image:archivoBase64})}); const data=await r.json(); addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null); archivoBase64=null; }
window.onload=()=>{ const c=localStorage.getItem('chat'); if(c)document.getElementById('chat').innerHTML=c; }
</script></body></html>