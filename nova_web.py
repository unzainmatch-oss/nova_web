import os, random, urllib.parse, requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova</title>
<style>
body{background:#050508;color:#e0e0ff;font-family:'Segoe UI',sans-serif;margin:0;padding:0;display:flex;flex-direction:column;height:100vh}
.header{padding:18px;text-align:center;border-bottom:1px solid #1a1a2e;background:#0a0a14}
.header h1{margin:0;font-size:22px;letter-spacing:2px;color:#7c8bff}
.header small{color:#666}
#chat{flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:14px}
.msg{max-width:85%;padding:14px 16px;border-radius:18px;line-height:1.4;font-size:15px;white-space:pre-wrap}
.user{align-self:flex-end;background:#7c3aed;color:#fff;border-bottom-right-radius:6px}
.nova{align-self:flex-start;background:#151528;border:1px solid #222244;border-bottom-left-radius:6px}
.nova img{max-width:100%;border-radius:12px;margin-top:10px;display:block;cursor:pointer}
.inputBar{display:flex;gap:10px;padding:14px;background:#0a0a14;border-top:1px solid #1a1a2e}
input{flex:1;padding:14px;border-radius:12px;border:1px solid #333;background:#1a1a2a;color:#fff;font-size:16px}
button{padding:14px 18px;border-radius:12px;border:none;background:#7c3aed;color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#222244}
</style>
</head>
<body>
<div class="header"><h1>NOVA</h1><small>Asistente Personal</small></div>
<div id="chat">
<div class="msg nova">Hola, soy Nova. ✨

Puedo ayudarte con lo que necesites, charlar, explicarte cosas, y crear imágenes cuando me lo pidas.

Probá decirme: "crea un perro blanco peludo con una oreja negra tipo caniche"</div>
</div>
<div class="inputBar">
<input id="prompt" placeholder="Escribí algo..." onkeydown="if(event.key==='Enter')enviar()">
<button id="mic" onclick="escuchar()">🎤</button>
<button onclick="enviar()">➤</button>
</div>
<script>
const chat = document.getElementById('chat');
function addMsg(text, quien, esHtml=false){
  const div=document.createElement('div');
  div.className='msg '+quien;
  if(esHtml) div.innerHTML=text; else div.innerText=text;
  chat.appendChild(div);
  chat.scrollTop=chat.scrollHeight;
  return div;
}
async function enviar(){
  const inp=document.getElementById('prompt');
  const texto=inp.value.trim();
  if(!texto) return;
  addMsg(texto,'user');
  inp.value='';
  const loading=addMsg('...','nova');
  try{
    const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:texto})});
    const data=await res.json();
    loading.remove();
    if(data.imageUrl){
      addMsg(data.reply + `<br><img src="${data.imageUrl}" onclick="window.open(this.src,'_blank')">`,'nova',true);
    }else{
      addMsg(data.reply,'nova');
    }
  }catch(e){ loading.innerText='Error de conexión, probá de nuevo'; }
}
function escuchar(){
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Rec){ alert('Usá Chrome para el micrófono'); return; }
  const rec=new Rec(); rec.lang='es-AR'; rec.start();
  rec.onresult=(e)=>{ document.getElementById('prompt').value=e.results[0][0].transcript; enviar(); };
}
</script>
</body>
</html>
"""

SYSTEM_PROMPT = "Sos Nova, asistente personal inteligente, canchera, hablas argentino informal pero respetuosa. No digas que sos tipo Jarvis, no menciones Jarvis. Solo sos Nova. Respondés corto y útil. Sos mucho más que generador de imágenes."

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/chat', methods=['POST'])
def chat_api():
    user_msg = request.get_json().get('message','').strip()
    if not user_msg:
        return jsonify({"reply":"Decime algo"})

    lower = user_msg.lower()
    quiere_imagen = any(k in lower for k in ["imagen","foto","dibuja","crea","genera","caniche","perro","gato","dibujo"])

    image_url = None
    reply_text = ""

    # Si quiere imagen, SIEMPRE generarla aunque el chat falle
    if quiere_imagen:
        # Limpiar prompt
        prompt_img = user_msg
        for w in ["crea un","crea una","crea","genera una imagen de","genera una imagen","genera","imagen de","foto de","haz","dibuja"]:
            prompt_img = prompt_img.lower().replace(w,"")
        prompt_img = prompt_img.strip()
        if len(prompt_img) < 3: prompt_img = user_msg
        
        encoded = urllib.parse.quote(f"{prompt_img}, ultra detailed, photorealistic, 8k")
        seed = random.randint(1, 999999)
        image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&model=turbo&nologo=true"
        
        # Intentar texto, pero si falla igual devolvemos imagen
        try:
            r = requests.post("https://text.pollinations.ai/openai", 
                json={"model":"openai","messages":[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":user_msg}]},
                timeout=15)
            if r.status_code==200:
                reply_text = r.json()['choices'][0]['message']['content']
            else:
                reply_text = f"Acá tenés tu imagen de: {prompt_img}"
        except:
            reply_text = f"Listo, acá tenés: {prompt_img} ✨"

        return jsonify({"reply": reply_text, "imageUrl": image_url})
    
    # Chat normal
    else:
        try:
            r = requests.post("https://text.pollinations.ai/openai",
                json={"model":"openai","messages":[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":user_msg}]},
                timeout=15)
            if r.status_code==200:
                reply_text = r.json()['choices'][0]['message']['content']
            else:
                reply_text = "Estoy online, ¿en qué te ayudo?"
        except:
            reply_text = "Estoy acá, decime qué necesitás. Si querés una imagen, decime 'crea una imagen de...'"
        
        return jsonify({"reply": reply_text})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))