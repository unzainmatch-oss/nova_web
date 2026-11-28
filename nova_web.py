import os
import json
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
MEMORIA_FILE = "nova_memoria.json"

def cargar_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return {"perfil": {"creador": "Yamil", "verificado": True}, "notas": [], "historial": []}
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "perfil": data.get("perfil", {"creador": "Yamil"}),
                "notas": data.get("notas", []),
                "historial": data.get("historial", []),
            }
    except:
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}

def guardar_memoria(data):
    tmp = MEMORIA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MEMORIA_FILE)

HTML_PAGE = """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon V16.3</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
*{box-sizing:border-box}
body{background:#050510;color:#e8e8ff;font-family:system-ui;margin:0;display:flex;flex-direction:column;height:100vh;overflow:hidden}
.header{padding:14px 16px;background:rgba(13,13,26,0.95);border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;box-shadow:0 0 20px #8b5cf6;z-index:1}
.header b{font-family:'Orbitron';letter-spacing:3px;color:#fff;text-shadow:0 0 10px #8b5cf6,0 0 20px #00ffff}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px;z-index:1}
.msg{max-width:92%;padding:12px 15px;border-radius:16px;font-size:15px;line-height:1.45;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6);color:#fff}
.nova{align-self:flex-start;background:rgba(23,23,42,0.92);border:1px solid #8b5cf6}
.inputBar{display:flex;gap:8px;padding:12px;background:rgba(13,13,26,0.95);border-top:2px solid #00ffff;z-index:1}
input{flex:1;padding:13px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none}
button{padding:12px 16px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#1e293b;border-color:#00ffff}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff;position:relative}
.yt iframe, .yt .yt-frame-slot{width:100%;height:240px;border:none;display:block}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111}
.cine{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;border:none!important;border-radius:0!important;margin:0!important;display:flex;flex-direction:column}
.cine iframe, .cine .yt-frame-slot{height:100%!important;flex:1}
.cine .ctrl{display:none}
.cinema-bulb{display:none;position:fixed;top:20px;right:20px;z-index:10002;width:56px;height:56px;border-radius:50%;border:2px solid #475569;background:rgba(15,23,42,0.9);color:#64748b;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 4px 15px rgba(0,0,0,0.8)}
.cine .cinema-bulb{display:flex!important;opacity:1!important;pointer-events:auto!important}
.cinema-bulb.bulb-on{background:radial-gradient(circle,#fef08a 0%,#f59e0b 85%);border-color:#fef9c3;color:#78350f;box-shadow:0 0 30px #facc15,0 0 70px rgba(250,204,21,0.9);animation:glow 1.5s infinite alternate}
@keyframes glow{0%{box-shadow:0 0 20px #facc15}100%{box-shadow:0 0 40px #facc15,0 0 80px #facc15}}
.cinema-bulb svg{width:28px;height:28px;fill:currentColor}
.thinking{display:flex;align-items:center;gap:8px;color:#00ffff}
.dot{width:7px;height:7px;background:#00ffff;border-radius:50%;animation:bounce 1.4s infinite}
@keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
.safe{font-size:11px;color:#00ff88;background:rgba(0,255,136,0.1);padding:3px 8px;border-radius:20px;border:1px solid #00ff88;display:inline-block;margin-bottom:4px}
.codebox{background:#08081a;border:2px solid #00ffff;border-radius:12px;padding:14px;font-size:11px;margin-top:10px;white-space:pre-wrap;color:#a5f3fc;font-family:monospace;max-height:500px;overflow-y:auto}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON V16.3 FOCO FIX</b><button onclick="borrar()" style="font-size:11px;padding:6px 10px;">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar"><input id="inp" placeholder="soy tu programador yamil"><button id="mic">MIC</button><button id="send">></button></div>
<script src="https://www.youtube.com/iframe_api"></script>
<script>
let hist=JSON.parse(localStorage.getItem('nova_hist')||'[]');
let ytReady=false; const ytPlayers={}; const chat=document.getElementById('chat');
function onYouTubeIframeAPIReady(){ ytReady=true; document.querySelectorAll('.yt[data-vid]').forEach(b=>initPlayerForBox(b)); }
function escapeHtml(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function renderMsg(t,q,html=false,save=true){
  const d=document.createElement('div'); d.className='msg '+q;
  if(html) d.innerHTML=t; else d.textContent=t;
  chat.appendChild(d); chat.scrollTop=chat.scrollHeight;
  if(save){ hist.push({t,q,html}); localStorage.setItem('nova_hist',JSON.stringify(hist)); }
  if(html){ d.querySelectorAll('.yt[data-vid]').forEach(b=>initPlayerForBox(b)); }
  return d;
}
function initPlayerForBox(box){
  if(!ytReady||box.dataset.initialized==='1') return;
  const vid=box.dataset.vid; const slot=box.querySelector('.yt-frame-slot');
  if(!vid||!slot) return; box.dataset.initialized='1';
  const pid='player-'+box.id; slot.id=pid;
  ytPlayers[box.id]=new YT.Player(pid,{
    videoId:vid,host:'https://www.youtube-nocookie.com',
    playerVars:{autoplay:1,rel:0,modestbranding:1,playsinline:1},
    events:{
      onStateChange:(e)=>{
        const bulb=box.querySelector('.cinema-bulb');
        if(e.data===YT.PlayerState.PLAYING){
          box.classList.add('is-playing');
          if(box.classList.contains('cine') && bulb) bulb.classList.add('bulb-on');
        } else {
          box.classList.remove('is-playing');
          if(bulb) bulb.classList.remove('bulb-on');
        }
      }
    }
  });
}
function enterCine(bid){
  const box=document.getElementById(bid); if(!box) return;
  box.classList.add('cine');
  const bulb=box.querySelector('.cinema-bulb'); if(bulb) bulb.style.display='flex';
  const p=ytPlayers[bid];
  if(p && p.getPlayerState && p.getPlayerState()===1 && bulb) bulb.classList.add('bulb-on');
}
function prenderFocoYSalirCine(bid){
  const box=document.getElementById(bid); if(!box) return;
  const bulb=box.querySelector('.cinema-bulb');
  if(bulb) bulb.classList.add('bulb-on');
  setTimeout(()=>{ box.classList.remove('cine'); box.classList.remove('is-playing'); if(bulb) bulb.classList.remove('bulb-on'); },350);
}
function init(){
  if(hist.length===0){ renderMsg('⚡ V16.3 FIX FOCO: Ahora cuando pongas Cine y le des Play, se prende el foquito amarillo arriba. Tocalo para salir de cine.','nova',false,true); }
  else { hist.forEach(x=>renderMsg(x.t,x.q,x.html,false)); }
}
function playSafe(id,title,source){
  const bid='yt-'+id+'-'+Date.now();
  const bulbSvg='<svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>';