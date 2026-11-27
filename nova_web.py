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
h1{font-size:28px;margin:20px 0}
input{width:90%;max-width:400px;padding:14px;border-radius:12px;border:1px solid #333;background:#1a1a1a;color:#fff;margin:10px 0;font-size:16px}
button{padding:14px 28px;border-radius:12px;border:none;background:#7c3aed;color:white;font-weight:bold;font-size:16px;cursor:pointer;margin-top:10px}
button:active{transform:scale(0.95)}
#resultado{margin-top:25px}
img{max-width:100%;border-radius:15px;box-shadow:0 10px 30px rgba(0,0,0,0.5)}
.loading{color:#aaa;margin-top:20px}
</style>
</head>
<body>
<h1>Nova Web ✨ FREE</h1>
<p style="color:#888">Versión gratis sin API key</p>
<input id="prompt" placeholder="Ej: astronauta en Marte, ultra realista...">
<br>
<button onclick="generar()">Generar Imagen</button>
<div id="resultado"></div>
<script>
async function generar(){
  const que = document.getElementById('prompt').value;
  if(!que){ alert('Escribí algo'); return; }
  document.getElementById('resultado').innerHTML = '<div class=loading>✨ Generando tu imagen... tarda 10 seg</div>';
  const res = await fetch('/generar', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({prompt: que})
  });
  const data = await res.json();
  if(data.url){
    document.getElementById('resultado').innerHTML = '<img src="'+data.url+'" onload="window.scrollTo(0,document.body.scrollHeight)"><br><br><button onclick=window.open(\\''+data.url+'\\')>Descargar</button>';
  } else {
    document.getElementById('resultado').innerHTML = 'Error: ' + (data.error || 'no se pudo');
  }
}
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/generar', methods=['POST'])
def generar():
    try:
        data = request.get_json()
        que = data.get('prompt', '').strip()
        if not que:
            return jsonify({"error": "Prompt vacio"}), 400
        
        # prompt mejorado para calidad HD
        prompt_mejorado = f"{que}, ultra realistic, 8k, highly detailed, sharp focus, cinematic lighting, professional photography"
        encoded = urllib.parse.quote(prompt_mejorado)
        
        # API GRATIS Pollinations - modelo FLUX (muy bueno y gratis)
        # No necesita key
        random_seed = os.urandom(4).hex()
        image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&model=flux&seed={random_seed}&enhance=true&nologo=true"
        
        return jsonify({"url": image_url})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)