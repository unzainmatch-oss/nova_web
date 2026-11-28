import os, base64, io, random, re
from flask import Flask, request, jsonify, render_template_string
import requests
from PIL import Image, ImageFilter

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Neon</title>
<style>
body{background:#0f0a1f;color:white;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#1a1230;border-bottom:2px solid #7c3aed;position:sticky;top:0;z-index:20}
.tools{display:flex;gap:6px;overflow-x:auto;padding:8px;background:#15102a}
.tool-btn{background:#252040;border:1px solid #7c3aed;color:white;padding:6px 12px;border-radius:20px;white-space:nowrap}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:94%;padding:12px;border-radius:16px;margin:8px 0}
.user{background:#7c3aed;margin-left:auto}
.bot{background:#252040}
.video-wrap{width:100%;aspect-ratio:16/9;background:black;border-radius:12px;overflow:hidden;margin-top:10px;border:1px solid #444}
.video-wrap iframe,.video-wrap video{width:100%;height:100%;border:none}
.video-actions{display:flex;gap:6px;margin-top:6px}
.mini-btn{background:#1f1a3a;border:1px solid #7c3aed;color:white;padding:5px 10px;border-radius:8px;font-size:12px}
/* SOLO ESTO CAMBIE - ESTILO NETFLIX */
.netflix-card{position:relative;width:100%;height:210px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #3a2d70;box-shadow:0 4px 15px rgba(0,0,0,0.5)}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(0,0,0,0.95) 10%, rgba(0,0,0,0.3) 60%, transparent 90%)}
.netflix-play{position:absolute;left:50%;top:46%;transform:translate(-50%,-50%);width:62px;height:62px;background:rgba(124,58,237,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:30px;border:2px solid white;backdrop-filter:blur(2px)}
.netflix-info{position:absolute;bottom:0;left:0;right:0;padding:12px}
.netflix-title{font-weight:bold;font-size:14