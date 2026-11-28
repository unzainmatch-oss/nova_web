import os
import json
import urllib.parse
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

MEMORIA_FILE = "nova_memoria.json"


def cargar_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return {"perfil": {}, "notas": [], "historial": []}
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "perfil": data.get("perfil", {}),
                "notas": data.get("notas", []),
                "historial": data.get("historial", []),
            }
    except (json.JSONDecodeError, OSError):
        return {"perfil": {}, "notas": [], "historial": []}


def guardar_memoria(data):
    tmp_file = MEMORIA_FILE + ".tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, MEMORIA_FILE)


HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nova Neon V16</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&display=swap');
    * { box-sizing: border-box; }
    body {
      background: #050510;
      color: #e8e8ff;
      font-family: system-ui, -apple-system, sans-serif;
      margin: 0;
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }
    body::before {
      content: '';
      position: fixed;
      inset: 0;
      background:
        radial-gradient(circle at 20% 30%, rgba(109, 40, 217, 0.16), transparent 42%),
        radial-gradient(circle at 80% 70%, rgba(0, 255, 255, 0.12), transparent 42%);
      pointer-events: none;
      z-index: 0;
    }
    .header {
      padding: 14px 16px;
      background: rgba(13, 13, 26, 0.95);
      border-bottom: 2px solid #8b5cf6;
      display: flex;
      justify-content: space-between;
      align-items: center;
      box-shadow: 0 0 20px rgba(139, 92, 246, 0.6);
      z-index: 1;
    }
    .header b {
      font-family: 'Orbitron', sans-serif;
      letter-spacing: 3px;
      color: #fff;
      text-shadow: 0 0 10px #8b5cf6, 0 0 20px #00ffff;
    }
    #chat {
      flex: 1;
      overflow-y: auto;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      z-index: 1;
    }
    .msg {
      max-width: 92%;
      padding: 12px 15px;
      border-radius: 16px;
      font-size: 15px;
      line-height: 1.45;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .user {
      align-self: flex-end;
      background: linear-gradient(135deg, #6d28d9, #8b5cf6);
      color: #fff;
      box-shadow: 0 0 15px rgba(109, 40, 217, 0.7);
      border: 1px solid #a78bfa;
    }
    .nova {
      align-self: flex-start;
      background: rgba(23, 23, 42, 0.92);
      border: 1px solid #8b5cf6;
      box-shadow: 0 0 10px rgba(139, 92, 246, 0.45);
    }
    .inputBar {
      display: flex;
      gap: 8px;
      padding: 12px;
      background: rgba(13, 13, 26, 0.95);
      border-top: 2px solid #00ffff;
      box-shadow: 0 -5px 20px rgba(0, 255, 255, 0.25);
      z-index: 1;
    }
    input {
      flex: 1;
      padding: 13px 14px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: #1c1c30;
      color: #fff;
      outline: none;
      font-size: 15px;
    }
    input:focus { border-color: #00ffff; }
    button {
      padding: 12px 16px;
      border-radius: 12px;
      border: 2px solid #8b5cf6;
      background: linear-gradient(135deg, #6d28d9, #4c1d95);
      color: #fff;
      font-weight: bold;
      cursor: pointer;
    }
    #mic { background: #1e293b; border-color: #00ffff; }
    .yt {
      background: #000;
      border-radius: 12px;
      overflow: hidden;
      margin-top: 8px;
      border: 2px solid #00ffff;
      position: relative;
    }
    .yt iframe, .yt .yt-frame-slot { width: 100%; height: 240px; border: none; display: block; }
    .yt .ctrl { display: flex; gap: 6px; padding: 8px; background: #111; }
    .cine {
      position: fixed !important;
      inset: 0 !important;
      width: 100vw !important;
      height: 100vh !important;
      z-index: 9999;
      background: #000 !important;
      border: none !important;
      border-radius: 0 !important;
      margin: 0 !important;
      display: flex;
      flex-direction: column;
    }
    .cine iframe, .cine .yt-frame-slot { height: 100% !important; flex: 1; }
    .cine .ctrl { display: none; }
    .cinema-bulb {
      display: none;
      position: fixed;
      top: 18px;
      right: 18px;
      z-index: 10001;
      width: 52px;
      height: 52px;
      border-radius: 50%;
      border: 2px solid #475569;
      background: rgba(15, 23, 42, 0.85);
      color: #64748b;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      padding: 0;
      box-shadow: 0 4px 15px rgba(0, 0, 0, 0.8);
      transition: opacity 0.35s ease, transform 0.25s ease, background 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
    }
    .cine .cinema-bulb { display: flex; }
    .cine.is-playing .cinema-bulb { opacity: 0; pointer-events: none; transform: scale(0.85); }
    .cinema-bulb svg { width: 26px; height: 26px; fill: currentColor; }
    .cinema-bulb.bulb-on {
      background: radial-gradient(circle, #fef08a 0%, #f59e0b 85%);
      border-color: #fef9c3;
      color: #78350f;
      box-shadow: 0 0 28px #facc15, 0 0 60px rgba(250, 204, 21, 0.85);
      transform: scale(1.12);
    }
    .thinking { display: flex; align-items: center; gap: 8px; color: #00ffff; }
    .dot { width: 7px; height: 7px; background: #00ffff; border-radius: 50%; animation: bounce 1.4s infinite; }
    @keyframes bounce { 0%, 80%, 100% { transform: scale(0); } 40% { transform: scale(1); } }
    .safe {
      font-size: 11px;
      color: #00ff88;
      background: rgba(0, 255, 136, 0.1);
      padding: 3px 8px;
      border-radius: 20px;
      border: 1px solid #00ff88;
      display: inline-block;
      margin-bottom: 4px;
    }
  </style>
</head>