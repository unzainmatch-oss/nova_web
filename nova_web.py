import os
import urllib.parse
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Web Free</title>
<style>
body{background:#0a0a0a;color:#fff;font-family:sans-serif;text-align:center;padding:20px;margin:0}
h1{font-size:28px;margin:15px 0 5px}
input{width:92%;max-width:420px;padding:16px;border-radius:14px;border:1px solid #333;background:#1a1a1a;color:#fff;margin:15px 0;font-size:16px}
button{background:#7c3aed;color:#fff;border:none;padding:15px 30px;border-radius:14px;font-weight:bold;font-size:17px;margin:10px;cursor:pointer}
#resultado img{width:100%;max-width:500px;border-radius:16px;margin-top:20px;box-shadow:0 0 30px #7c3aed44}
.loading{margin-top:30px;color:#aaa;font-size:18px}
.sub{color:#666;font-size:14px;margin-bottom:15px}
</style>
</head>
<body>
<h1>Nova Web ✨ FREE</h1>
<div class="sub">100% Gratis - sin claves</div>
<input id="prompt" placeholder="Describe tu imagen, ej: gatito astronauta...">
<br>
<button onclick="generar()">GENERAR</button>
<div id="resultado"></div>
<script>
let lastUrl = "";
async function generar(){
  const q = document.getElementById('prompt').value;
  if(!q){ alert('Escribí algo primero'); return; }
  document.getElementById('resultado').innerHTML = '<div class=loading>⏳ Generando... 8-15 segundos<br><small>No cierres la página</small></div>';
  try {
    const res = await fetch('/generar', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({prompt: q})
    });
    const data = await res.json();
    if(!data.url) throw new Error(data.error||'error');
    lastUrl = data.url;
    // Mostrar imagen directo en la página
    document.getElementById('resultado').innerHTML = `
      <img id="imgGen" src="${data.url}" alt="generada">
      <br>
      <button onclick="descargar()">⬇️ Descargar imagen</button>
      <button onclick="compartir()" style="background:#222">🔗 Copiar link</button>
    `;
  } catch(e){
    document.getElementById('resultado').innerHTML = '❌ Error: '+e.message;
  }
}
function descargar(){
  // descarga sin salir de la pagina
  const a = document.createElement('a');
  a.href = lastUrl;
  a.download = 'nova-'+Date.now()+'.jpg';
  a.target = '_blank';
  document.body.appendChild(a);
  a.click();
  a.remove();
}
function compartir(){
  navigator.clipboard.writeText(lastUrl);
  alert('Link copiado!');
}
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/generar', methods=['POST'])
def generar_img():
    data = request.get_json()
    prompt = data.get('prompt','').strip()
    if not prompt:
        return jsonify({"error":"prompt vacio"}),400
    
    # Prompt mejorado para HD
    full_prompt = f"{prompt}, high quality, ultra detailed, 4k, cinematic"
    encoded = urllib.parse.quote(full_prompt)
    
    # SEMILLA aleatoria para que no repita la misma imagen
    import random
    seed = random.randint(1, 9999999)
    
    # URL directa de imagen GRATIS
    image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&model=turbo&enhance=false&nologo=true"
    
    return jsonify({"url": image_url})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)