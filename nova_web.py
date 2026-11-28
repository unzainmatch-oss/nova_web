import os
import re
import json
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
MEMORIA_FILE = "nova_memoria.json"

def cargar_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            return {
                "perfil": d.get("perfil", {"creador": "Yamil"}),
                "notas": d.get("notas", []),
                "historial": d.get("historial", []),
            }
    except:
        return {"perfil": {"creador": "Yamil"}, "notas": [], "historial": []}

def guardar_memoria(data):
    tmp = MEMORIA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MEMORIA_FILE)

HTML_PAGE = """
<!DOCTYPE html><html lang="es"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Nova Neon</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
*{box-sizing:border-box}html,body{height:100%;margin:0}
body{background:#050510;color:#e8e8ff;font-family:system-ui;display:flex;flex-direction:column;overflow:hidden}
.header{padding:14px 16px;background:#0d0d1a;border-bottom:2px solid #8b5cf6;display:flex;justify-content:space-between;align-items:center;z-index:10;flex-shrink:0}
.header b{font-family:'Orbitron';letter-spacing:4px;color:#fff;text-shadow:0 0 10px #8b5cf6,0 0 20px #00ffff}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:92%;padding:12px 15px;border-radius:16px;font-size:15px;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#8b5cf6)}
.nova{align-self:flex-start;background:rgba(23,23,42,0.92);border:1px solid #8b5cf6}
.inputBar{position:sticky;bottom:0;display:flex;gap:8px;padding:12px;padding-bottom:calc(12px + env(safe-area-inset-bottom));background:#0d0d1a;border-top:2px solid #00ffff;z-index:20;flex-shrink:0}
input{flex:1;padding:14px;border-radius:12px;border:2px solid #8b5cf6;background:#1c1c30;color:#fff;outline:none;font-size:16px}
button{padding:12px 16px;border-radius:12px;border:2px solid #8b5cf6;background:linear-gradient(135deg,#6d28d9,#4c1d95);color:#fff;font-weight:bold;cursor:pointer}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px;border:2px solid #00ffff;position:relative}
.yt iframe,.yt .yt-frame-slot{width:100%;height:260px;border:none;display:block}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111;flex-wrap:wrap}
.cine{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe,.cine .yt-frame-slot{height:100%!important;flex:1}
.cine .ctrl{display:none}
.cinema-bulb{display:none;position:fixed;top:20px;right:20px;z-index:10002;width:56px;height:56px;border-radius:50%;background:rgba(15,23,42,0.9);color:#64748b;align-items:center;justify-content:center;cursor:pointer;border:2px solid #475569}
.cine .cinema-bulb{display:flex!important}
.cinema-bulb.bulb-on{background:radial-gradient(circle,#fef08a 0%,#f59e0b 85%);color:#78350f;box-shadow:0 0 30px #facc15;border-color:#fef9c3}
.cinema-bulb svg{width:28px;height:28px;fill:currentColor}
.safe{font-size:11px;color:#00ff88;border:1px solid #00ff88;padding:3px 8px;border-radius:20px;display:inline-block;margin-bottom:4px}
.webcard{background:rgba(16,16,42,0.9);border:1px solid #00ffff;border-radius:12px;padding:10px;margin-top:8px}
.webcard a{color:#00ffff}
</style>
</head>
<body>
<div class="header"><b>NOVA NEON</b><button onclick="borrar()" style="font-size:11px">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar"><input id="inp" placeholder="Ej: Superman 2025"><button id="mic">MIC</button><button id="send">></button></div>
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
  ytPlayers[box.id]=new YT.Player(pid,{videoId:vid,host:'https://www.youtube-nocookie.com',playerVars:{autoplay:1,rel:0,modestbranding:1,playsinline:1},
  events:{onStateChange:(e)=>{ const bulb=box.querySelector('.cinema-bulb'); if(e.data===1){ box.classList.add('is-playing'); if(box.classList.contains('cine')&&bulb) bulb.classList.add('bulb-on'); } else { box.classList.remove('is-playing'); if(bulb) bulb.classList.remove('bulb-on'); } }}});
}
function enterCine(b