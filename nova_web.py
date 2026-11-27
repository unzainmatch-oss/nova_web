import os, random, urllib.parse, requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova - Jarvis</title>
<style>
body{background:#050508;color:#e0e0ff;font-family:'Segoe UI',sans-serif;margin:0;padding:0;display:flex;flex-direction:column;height:100vh}
.header{padding:18px;text-align:center;border-bottom:1px solid #1a1a2e;background:#0a0a14}
.header h1{margin:0;font-size:22px;letter-spacing:2px;color:#7c8bff}
.header small{color:#666}
#chat{flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:14px}
.msg{max-width:85%;padding:14px 16px;border-radius:18px;line-height:1.4;font-size:15px}
.user{align-self:flex-end;background:#7c3aed;color:#fff;border-bottom-right-radius:6px}
.nova{align-self:flex-start;background:#151528;border:1px solid #222244;border-bottom-left-radius:6px}
.nova img{max-width:100%;border-radius:12px;margin-top:10px;display:block}
.inputBar{display:flex;gap:10px;padding:14px;background:#0a0a14;border-top:1px solid #1a1a2e}
input{flex:1;padding:14px;border-radius:12px;border:1px solid #333;background:#1a1a2a;color:#fff;font-size:16px}
button{padding:14px 18px;border-radius:12px;border:none;background:#7c3aed;color:#fff;font-weight:bold;cursor:pointer}
#mic{background:#222244}
</style>
</head>
<body>
<div class="header"><h1>NOVA // JARVIS</h1><small>Online - Free Version</small></div>
<div id="chat">
<div class="msg nova">Hola, soy Nova. Soy tu asistente tipo Jarvis. ✨<br><br>Puedo hablar con vos, ayudarte con tareas, explicarte cosas, contar chistes, y si me decís <b>"crea una imagen de..."</b> te la genero al instante. ¿Qué hacemos?</div>
</div>
<div class="inputBar">
<input id="prompt" placeholder="Hablame... ej: crea una imagen de un perro cyberpunk" onkeydown="if(event.key==='Enter')enviar()">
<button id="mic" onclick="escuchar()">🎤</button>
<button onclick="enviar()">➤</button>
</div>
<script>
const chat = document.getElementById('chat');
function addMsg(text, quien, esImagen=false){
  const div=document.createElement('div');
  div.className='msg '+quien;
  if(esImagen){ div.innerHTML=text; } else { div.innerText=text; }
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
  const loading=addMsg('Pensando...','nova');
  try{
    const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:texto})});
    const data=await res.json();
    loading.remove();
    if(data.imageUrl){
      addMsg(data.reply + `<br><img src="${data.imageUrl}?t=${Date.now()}" onload="chat.scrollTop=chat.scrollHeight"><br><small style='color:#888'>Toca la imagen para descargar</small>`,'nova',true);
    }else{
      addMsg(data.reply,'nova');
    }
    // Voz tipo Jarvis si está activada
    if('speechSynthesis' in window && data.reply){
      let utter=new SpeechSynthesisUtterance(data.reply.substring(0,200));
      utter.lang='es-AR'; utter.rate=1.05; speechSynthesis.speak(utter);
    }
  }catch(e){ loading.innerText='Error: '+e.message; }
}
function escuchar(){
  if(!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)){ alert('Tu navegador no soporta micrófono, usá Chrome'); return; }
  const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
  const rec=new Rec(); rec.lang='es-AR'; rec.start();
  rec.onresult=(e)=>{ document.getElementById('prompt').value=e.results[0][0].transcript; enviar(); };
}
</script>
</body>
</html>
"""

# Memoria simple
SYSTEM_PROMPT = "Sos Nova, una asistente IA tipo Jarvis de Iron Man. Sos inteligente, canchera, graciosa, hablas argentino, sos útil. Respondés corto, claro, sin vueltas. Si el usuario pide imagen, decís que la estás creando. No sos solo generador de imagenes, sos asistente completo: podes explicar, ayudar a programar, dar ideas, aconsejar. Si te piden algo de imagenes, incluye la palabra [IMAGEN] al final de tu respuesta."

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/chat', methods=['POST'])
def chat_api():
    try:
        user_msg = request.get_json().get('message','')
        if not user_msg:
            return jsonify({"reply":"Decime algo"})

        lower = user_msg.lower()
        # Detectar si quiere imagen
        quiere_imagen = any(k in lower for k in ["imagen","foto","dibuja","crea una imagen","genera una imagen","picture","draw","image"])
        
        image_url = None
        reply_text = ""

        # 1. Si quiere imagen, generarla con pollinations
        if quiere_imagen:
            # sacar el prompt de imagen
            prompt_img = user_msg.replace("crea una imagen de","").replace("genera una imagen de","").replace("imagen de","").replace("haz una imagen","").strip()
            if len(prompt_img) < 5: prompt_img = user_msg
            encoded = urllib.parse.quote(f"{prompt_img}, ultra detailed, cinematic")
            seed = random.randint(1, 9999999)
            image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&model=flux&nologo=true&enhance=true"
            # Respuesta de texto con IA gratis
            try:
                r = requests.post("https://text.pollinations.ai/openai", json={
                    "model": "openai",
                    "messages": [{"role":"system","content": SYSTEM_PROMPT},{"role":"user","content": user_msg}],
                    "jsonMode": False
                }, timeout=20)
                if r.status_code == 200:
                    reply_text = r.json()['choices'][0]['message']['content'].replace("[IMAGEN]","").strip()
                else:
                    reply_text = f"Listo, generando tu imagen de: {prompt_img} ✨"
            except:
                reply_text = f"Generando imagen de: {prompt_img} 🔮"
            
            return jsonify({"reply": reply_text, "imageUrl": image_url})
        
        # 2. Si NO quiere imagen, chat normal tipo Jarvis GRATIS
        else:
            try:
                r = requests.post("https://text.pollinations.ai/openai", json={
                    "model": "openai",
                    "messages": [{"role":"system","content": SYSTEM_PROMPT},{"role":"user","content": user_msg}],
                }, timeout=25)
                if r.status_code == 200:
                    reply_text = r.json()['choices'][0]['message']['content']
                else:
                    reply_text = "Estoy teniendo interferencia, señor. Intentá de nuevo en 5 segundos."
            except Exception as e:
                reply_text = f"Ups, mi núcleo tuvo un lag: {str(e)[:100]}. Probá de nuevo."

            return jsonify({"reply": reply_text})

    except Exception as e:
        return jsonify({"reply": f"Error en mi sistema: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT",10000)))