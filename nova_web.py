import os
import re
import random
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

DOG = "https://i.imgur.com/8Km9tLL.jpg"

HTML = '''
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
<div style="font-size:11px