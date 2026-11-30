import os, base64, random, re, secrets, hmac, hashlib, time, html
from flask import Flask, request, jsonify, render_template_string
import requests
from google import genai
from google.genai import types

app = Flask(__name__)

# --- TU HTML igual, solo cambié 2 líneas del JS para seguridad ---
HTML = """... tu mismo HTML pero cambia esta función:
function openCine(id,title){
  const safeTitle = (title||'video').substring(0,100);
  document.getElementById('cineTitle').innerText=safeTitle;
  ...
}
..."""

def buscar_youtube(q):
    try:
        url=f"https://www.youtube.com/results?search_query={requests.utils.quote(q)}"
        r=requests.get(url, timeout=8, headers={"User-Agent":"Mozilla/5.0"})
        # saca id + titulo
        data = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})".*?"title":\{"runs":\[{"text":"([^"]+)"', r.text)
        res = []
        seen=set()
        for vid, title in data:
            if vid not in seen:
                seen.add(vid)
                res.append({"id":vid,"title":html.unescape(title)[:80]})
            if len(res)>=8: break
        return res
    except: return []

SECRET=os.environ.get("NOVA_SECRET","")
# ... resto de tu código de keys igual ...

_client=None
def get_client():
    global _client
    if _client is None:
        _client=genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=9000))
    return _client

@app.route("/api/chat", methods=["POST"])
def chat():
    # ... tu validación de key ...
    # modelos REALES que existen hoy:
    for m in ["gemini-2.5-flash-lite","gemini-2.0-flash","gemini-2.0-flash-lite"]:
        try:
            r=client.models.generate_content(model=m, contents=contents, config=cfg)
            return jsonify({"text":r.text})
        except Exception as ex:
            continue