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
body{background:#070710;color:#e8e8ff;font-family:system-ui;margin:0;display:flex;flex-direction:column;height:100vh}
.header{padding:14px;background:#0d0d1a;border-bottom:1px solid #222;display:flex;justify-content:space-between;align-items:center}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:88%;padding:12px 15px;border-radius:16px;font-size:15px;line-height:1.45;white-space:pre-wrap;word-break:break-word}
.user{align-self:flex-end;background:#6d28d9;color:#fff}
.nova{align-self:flex-start;background:#17172a;border:1px solid #2a2a4a}
.nova img{max-width:100%;border-radius:12px;margin-top:8px;cursor:pointer}
.inputBar{display:flex;gap:8px;padding:10px;background:#0d0d1a;border-top:1px solid #222}
input{flex:1;padding:14px;border-radius:12px;border:1px solid #333;background:#1c1c30;color:#fff;font-size:16px;outline:none}
button{padding:14px 18px;border-radius:12px;border:none;background:#6d28d9;color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#2a2a4a}
.yt{background:#000;border-radius:12px;overflow:hidden;margin-top:8px}
.yt iframe{width:100%;height:230px;border:none}
.yt .ctrl{display:flex;gap:6px;padding:8px;background:#111}
.yt .ctrl button{background:#222;font-size:12px;padding:8px 12px}
.cine{position:fixed!important;top:0;left:0;width:100vw!important;height:100vh!important;z-index:9999;background:#000!important;display:flex;flex-direction:column}
.cine iframe{height:100%!important;flex:1}
.src{font-size:11px;color:#666;margin-top:6px}
</style>
</head>
<body>
<div class="header"><b style="color:#8b7bff;letter-spacing:2px">NOVA</b><button onclick="borrar()" style="background:#222;font-size:11px;padding:6px 10px;border-radius:8px">Borrar</button></div>
<div id="chat"></div>
<div class="inputBar">
<input id="inp" placeholder="H