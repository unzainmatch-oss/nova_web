from flask import Flask, request, jsonify, render_template_string
import urllib.parse
import random
import datetime

app = Flask(__name__)

memoria = {
    "nombre": "Yamil",
    "datos": []
}

# HTML con el chat bonito
HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Web</title>
<style>
body{background:#0f0f0f;color:white;font-family:sans-serif;margin:0}
#chat{padding:15px;height:80vh;overflow:auto}
.user{background:#2a2a2a;padding:10px;border-radius:15px;margin:8px 0;text-align:right}
.bot{background:#1e3a5f;padding:10px;border-radius:15px;margin:8px 0}
input{width:75%;padding:12px;border-radius:20px;border:none;background:#222;color:white}
button{width:20%;padding:12px;border-radius:20px;border:none;background:#3b82f6;color:white}
img{max-width:100%;border-radius:15px;margin-top:10px}
</style>
</head>
<body>
<div id="chat"><div class="bot">Hola {{nombre}}! Soy Nova. Pedime: crea una imagen de lluvia, crea un paisaje, buscar noticias, etc.</div></div>
<div style="display:flex;padding:10px;position:fixed;bottom:0;width:100%;background:#0f0f0f">
<input id="msg" placeholder="Escribi algo..."><button onclick="enviar()">Enviar</button>
</div>
<script>
async function enviar(){
  let texto = document.getElementById('msg').value;
  if(!texto) return;
  let chat = document.getElementById('chat');
  chat.innerHTML += `<div class="user">${texto}</div>`;
  document.getElementById('msg').value = '';
  let res = await fetch('/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({msg:texto})});
  let data = await res.json();
  if(data.tipo == 'imagen'){
    chat.innerHTML += `<div class="bot">${data.texto}<br><img src="${data.url}"></div>`;
  } else {
    chat.innerHTML += `<div class="bot">${data.texto}</div>`;
  }
  chat.scrollTop = chat.scrollHeight;
}
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML, nombre=memoria["nombre"])

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    texto = data.get("msg","")
    lim = texto.lower()

    # 1. NOMBRE
    if "me llamo" in lim:
        nombre = texto.split("me llamo")[-1].strip().title()
        memoria["nombre"] = nombre
        return jsonify({"tipo":"texto","texto": f"Perfecto, me quedo que te llamas {nombre}."})

    # 2. MEMORIA YERBA
    if "recorda" in lim or "recordá" in lim:
        memoria["datos"].append(texto)
        return jsonify({"tipo":"texto","texto": f"Listo {memoria['nombre']}, lo recuerdo: {texto}"})

    # 3. IMAGENES HD REALES - ESTO ARREGLA LO FEO
    if "crea una imagen" in lim or "crea un paisaje" in lim or "imagen de" in lim:
        # sacamos lo que quiere
        que = texto.replace("crea una imagen de","").replace("crea un paisaje","").replace("crea una imagen","").replace("Crea","").strip()
        if not que: que = "beautiful landscape of Formosa Argentina at sunset"

        # PROMPT PRO para que salga HD
        prompt_hd = f"{que}, ultra realistic, 8