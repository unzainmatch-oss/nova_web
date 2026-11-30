import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template_string
from google import genai
from google.genai import types

app = Flask(__name__)

# Asegúrate de tener GEMINI_API_KEY configurada en las variables de entorno de Render
client = genai.Client()

# Zona horaria de Argentina (-03:00)
ZONA_HORARIA = ZoneInfo("America/Argentina/Buenos_Aires")

def obtener_hora():
    return datetime.now(ZONA_HORARIA).strftime('%H:%M')

def init_db():
    conn = sqlite3.connect('chat.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT,
            text TEXT,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nova - Sistema Ejecutivo</title>
<style>
body { background: #121212; color: #e0e0e0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; display: flex; flex-direction: column; height: 100vh; }
.header { padding: 15px; background: #1f1f1f; border-bottom: 1px solid #333; display: flex; justify-content: space-between; align-items: center; }
.header b { color: #ffffff; font-size: 1.1rem; }
.clear-btn { background: #333; color: #ccc; padding: 6px 12px; font-size: 0.8rem; border-radius: 6px; border: 1px solid #444; cursor: pointer; }
.clear-btn:hover { background: #444; color: #fff; }
.chat { flex: 1; padding: 15px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
.msg { max-width: 75%; padding: 10px 14px 22px 14px; border-radius: 8px; position: relative; font-size: 0.95rem; line-height: 1.4; word-wrap: break-word; white-space: pre-wrap; }
.user { background: #005c4b; color: #fff; align-self: flex-end; border-top-right-radius: 0; }
.bot { background: #202c33; color: #e9edef; align-self: flex-start; border-top-left-radius: 0; }
.timestamp { font-size: 0.7rem; color: #8696a0; position: absolute; bottom: 4px; right: 8px; }
.input-area { padding: 12px; background: #1f1f1f; display: flex; gap: 10px; border-top: 1px solid #333; }
input { flex: 1; padding: 10px 14px; background: #2a2a2a; border: 1px solid #444; color: white; border-radius: 6px; outline: none; font-size: 0.95rem; }
.send-btn { padding: 10px 20px; background: #00a884; color: white; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; }
.send-btn:hover { background: #008f72; }
.send-btn:disabled { background: #444; cursor: not-allowed; }
</style>
</head>
<body>
<div class="header">
    <b>Nova - Asistente Analítico</b>
    <button class="clear-btn" onclick="limpiarHistorial()">Limpiar chat</button>
</div>
<div class="chat" id="chat"></div>
<div class="input-area">
    <input type="text" id="userInput" placeholder="Escriba su mensaje..." autofocus onkeypress="if(event.key === 'Enter') enviarMensaje()">
    <button class="send-btn" id="sendBtn" onclick="enviarMensaje()">Enviar</button>
</div>

<script>
async function cargarHistorial() {
    let res = await fetch('/historial');
    let data = await res.json();
    let chat = document.getElementById('chat');
    chat.innerHTML = '';
    data.forEach(m => {
        agregarBurbuja(m.sender, m.text, m.timestamp);
    });
}

async function limpiarHistorial() {
    if (!confirm('¿Borrar todo el historial de mensajes?')) return;
    await fetch('/limpiar', { method: 'POST' });
    document.getElementById('chat').innerHTML = '';
}

function agregarBurbuja(sender, text, timestamp) {
    let chat = document.getElementById('chat');
    let div = document.createElement('div');
    div.className = `msg ${sender}`;
    
    let textNode = document.createTextNode(text);
    let timeSpan = document.createElement('span');
    timeSpan.className = 'timestamp';
    timeSpan.textContent = timestamp;
    
    div.appendChild(textNode);
    div.appendChild(timeSpan);
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}

async function enviarMensaje() {
    let input = document.getElementById('userInput');
    let btn = document.getElementById('sendBtn');
    let texto = input.value.trim();
    if (!texto) return;

    input.value = '';
    input.disabled = true;
    btn.disabled = true;

    let horaActual = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    agregarBurbuja('user', texto, horaActual);

    try {
        let res = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: texto })
        });
        let data = await res.json();
        agregarBurbuja('bot', data.reply, data.timestamp);
    } catch (e) {
        agregarBurbuja('bot', 'Error de conexión con el servidor.', horaActual);
    } finally {
        input.disabled = false;
        btn.disabled = false;
        input.focus();
    }
}

window.onload = cargarHistorial;
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/historial', methods=['GET'])
def historial():
    conn = sqlite3.connect('chat.db')
    cursor = conn.cursor()
    cursor.execute('SELECT sender, text, timestamp FROM messages ORDER BY id ASC')
    rows = cursor.fetchall()
    conn.close()
    return jsonify([{'sender': r[0], 'text': r[1], 'timestamp': r[2]} for r in rows])

@app.route('/limpiar', methods=['POST'])
def limpiar():
    conn = sqlite3.connect('chat.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM messages')
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@app.route('/chat', methods=['POST'])
def chat():
    user_msg = request.json.get('message', '')
    now = obtener_hora()

    conn = sqlite3.connect('chat.db')
    cursor = conn.cursor()

    cursor.execute('INSERT INTO messages (sender, text, timestamp) VALUES (?, ?, ?)', ('user', user_msg, now))
    
    cursor.execute('SELECT sender, text FROM messages ORDER BY id DESC LIMIT 20')
    recent_rows = reversed(cursor.fetchall())
    
    contents = []
    for sender, text in recent_rows:
        role = 'user' if sender == 'user' else 'model'
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))

    try:
        response = client.models.generate_content(
            model='gemini-3.8-flash',
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction="Eres Nova, un asistente ejecutivo y analítico. Responde de forma clara, precisa y profesional."
            )
        )
        bot_reply = response.text
    except Exception as e:
        bot_reply = f"Error al consultar el modelo: {str(e)}"

    reply_time = obtener_hora()
    cursor.execute('INSERT INTO messages (sender, text, timestamp) VALUES (?, ?, ?)', ('bot', bot_reply, reply_time))
    conn.commit()
    conn.close()

    return jsonify({'reply': bot_reply, 'timestamp': reply_time})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)