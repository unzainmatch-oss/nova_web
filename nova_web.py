import os
from flask import Flask, request, jsonify, render_template_string
from openai import OpenAI

app = Flask(__name__)
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova Web</title>
<style>
body{background:#000;color:#fff;font-family:sans-serif;text-align:center;padding:20px}
input{width:90%;padding:12px;border-radius:10px;border:none;margin:10px 0}
button{padding:12px 20px;border-radius:10px;border:none;background:#7c3aed;color:white;font-weight:bold}
img{max-width:100%;margin-top:20px;border-radius:15px}
</style>
</head>
<body>
<h1>Nova Web ✨</h1>
<input id="prompt" placeholder="Describe tu imagen...">
<br>
<button onclick="generar()">Generar</button>
<div id="resultado"></div>
<script>
async function generar(){
  const que = document.getElementById('prompt').value;
  document.getElementById('resultado').innerHTML = 'Generando...';
  const res = await fetch('/generar', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({prompt: que})
  });
  const data = await res.json();
  if(data.url){
    document.getElementById('resultado').innerHTML = '<img src="'+data.url+'">';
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
        que = data.get('prompt', '')
        if not que:
            return jsonify({"error": "Prompt vacio"}), 400
        
        # ARREGLADO: todo en una sola linea
        prompt_hd = f"{que}, ultra realistic, 8k, highly detailed, sharp focus, cinematic lighting"
        
        response = client.images.generate(
            model="dall-e-3",
            prompt=prompt_hd,
            size="1024x1024",
            quality="hd",
            n=1
        )
        url = response.data[0].url
        return jsonify({"url": url})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)