import os
import json
import random
import math
import wave
import array
import urllib.parse
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, render_template_string

try:
    from PIL import Image, ImageDraw
    PILLOW_DISPONIBLE = True
except ImportError:
    PILLOW_DISPONIBLE = False

app = Flask(__name__)

ARCHIVO_MEMORIA = "memoria_web.json"
CARPETA_SALIDA = "nova_creaciones"
os.makedirs(CARPETA_SALIDA, exist_ok=True)


def cargar_memoria():
    if os.path.exists(ARCHIVO_MEMORIA):
        try:
            with open(ARCHIVO_MEMORIA, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("recuerdos", [])
                data.setdefault("contactos", {})
                return data
        except Exception:
            pass
    return {"recuerdos": [], "contactos": {}}


def guardar_memoria(mem):
    with open(ARCHIVO_MEMORIA, "w", encoding="utf-8") as f:
        json.dump(mem, f, indent=4, ensure_ascii=False)


memoria = cargar_memoria()


def generar_imagen_web(descripcion):
    if not PILLOW_DISPONIBLE:
        return None
    ancho, alto = 500, 500
    img = Image.new("RGB", (ancho, alto), (35, 55, 95))
    dibujo = ImageDraw.Draw(img)
    desc_lim = (descripcion or "").lower()

    if any(p in desc_lim for p in ["lluvia", "llover", "tormenta"]):
        dibujo.rectangle([0, 0, ancho, 350], fill=(45, 55, 72))
        dibujo.rectangle([0, 350, ancho, alto], fill=(25, 32, 42))
        for nx in [80, 220, 360]:
            dibujo.ellipse([nx - 40, 45, nx + 40, 100], fill=(95, 105, 125))
        for _ in range(90):
            gx = random.randint(10, ancho - 10)
            gy = random.randint(105, 360)
            dibujo.line([gx, gy, gx - 5, gy + 14], fill=(135, 205, 255), width=2)
    else:
        dibujo.rectangle([0, 0, ancho, 320], fill=(75, 155, 235))
        dibujo.ellipse([370, 45, 430, 105], fill=(255, 215, 60))
        dibujo.polygon([(0, 320), (130, 170), (260, 320)], fill=(85, 98, 125))
        dibujo.polygon([(190, 320), (350, 190), (500, 320)], fill=(65, 78, 105))
        dibujo.rectangle([0, 315, ancho, alto], fill=(52, 145, 72))

    dibujo.rectangle([24, alto - 95, ancho - 24, alto - 24], fill=(15, 15, 20), outline=(255, 215, 0), width=2)
    dibujo.text((38, alto - 68), f"NOVA: {(descripcion or 'Arte')[:28]}", fill=(255, 255, 255))

    nombre = f"nova_img_{datetime.now().strftime('%H%M%S')}.png"
    ruta = os.path.join(CARPETA_SALIDA, nombre)
    img.save(ruta)
    return nombre


def generar_gif_web(descripcion):
    if not PILLOW_DISPONIBLE:
        return None
    ancho, alto = 280, 280
    frames = []
    for i in range(14):
        t = i / 14
        frame = Image.new("RGB", (ancho, alto), (25, 35, 60))
        draw = ImageDraw.Draw(frame)
        cx = int(ancho / 2 + math.cos(t * 2 * math.pi) * 65)
        cy = int(alto / 2 + math.sin(t * 2 * math.pi) * 55)
        draw.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=(255, 215, 0))
        draw.text((16, 14), f"NOVA: {(descripcion or 'Anim')[:20]}", fill=(255, 255, 255))
        frames.append(frame)

    nombre = f"nova_anim_{datetime.now().strftime('%H%M%S')}.gif"
    ruta = os.path.join(CARPETA_SALIDA, nombre)
    frames[0].save(ruta, save_all=True, append_images=frames[1:], duration=85, loop=0)
    return nombre


def generar_wav_web(es_cancion=False):
    frecuencia_muestreo = 22050
    if es_cancion:
        prefijo = "nova_cancion"
        duracion_objetivo = 120.0  # Al menos 2 minutos (120 segundos)

        secciones = [
            [
                (523.25, 0.30), (659.25, 0.30), (783.99, 0.30), (880.00, 0.45),
                (783.99, 0.30), (659.25, 0.30), (587.33, 0.45), (0.0, 0.15),
                (659.25, 0.25), (783.99, 0.25), (987.77, 0.35), (1046.50, 0.50),
            ],
            [
                (440.00, 0.45), (523.25, 0.35), (659.25, 0.45), (587.33, 0.40),
                (493.88, 0.45), (587.33, 0.35), (659.25, 0.50), (0.0, 0.20),
                (523.25, 0.30), (493.88, 0.30), (440.00, 0.55),
            ],
            [
                (783.99, 0.22), (659.25, 0.22), (783.99, 0.22), (1046.50, 0.35),
                (880.00, 0.22), (783.99, 0.22), (659.25, 0.22), (523.25, 0.40),
                (587.33, 0.25), (659.25, 0.25), (783.99, 0.25), (880.00, 0.45),
            ],
        ]

        bajos = [130.81, 110.00, 87.31, 98.00]

        eventos = []
        tiempo_acumulado = 0.0
        idx_sec = 0
        idx_bajo = 0

        while tiempo_acumulado < duracion_objetivo:
            sec_actual = secciones[idx_sec % len(secciones)]
            if idx_sec % 4 == 3:
                sec_actual = list(reversed(sec_actual))

            for freq, dur in sec_actual:
                if tiempo_acumulado + dur > duracion_objetivo:
                    dur = max(0.05, duracion_objetivo - tiempo_acumulado)
                bajo_freq = bajos[idx_bajo % len(bajos)]
                eventos.append((freq, bajo_freq, dur))
                tiempo_acumulado += dur
                if tiempo_acumulado >= duracion_objetivo:
                    break

            idx_sec += 1
            idx_bajo += 1
    else:
        prefijo = "nova_audio"
        eventos = [
            (523.25, 0.0, 0.20),
            (659.25, 0.0, 0.20),
            (783.99, 0.0, 0.35),
        ]

    nombre = f"{prefijo}_{datetime.now().strftime('%H%M%S')}.wav"
    ruta = os.path.join(CARPETA_SALIDA, nombre)

    muestras = array.array("h")
    dos_pi = 2.0 * math.pi
    fase_mel = 0.0
    fase_bajo = 0.0

    with wave.open(ruta, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(frecuencia_muestreo)

        for freq_mel, freq_bajo, dur in eventos:
            total_n = max(1, int(frecuencia_muestreo * dur))
            fade_n = min(160, total_n // 4)
            paso_mel = dos_pi * freq_mel / frecuencia_muestreo
            paso_bajo = dos_pi * freq_bajo / frecuencia_muestreo

            for n in range(total_n):
                if n < fade_n:
                    env = n / max(1, fade_n)
                elif n > total_n - fade_n:
                    env = (total_n - n) / max(1, fade_n)
                else:
                    env = 1.0

                onda_mel = 0.0
                if freq_mel > 0:
                    onda_mel = 0.8 * math.sin(fase_mel) + 0.2 * math.sin(2.0 * fase_mel)
                    fase_mel = (fase_mel + paso_mel) % dos_pi

                onda_bajo = 0.0
                if freq_bajo > 0 and es_cancion:
                    onda_bajo = 0.45 * math.sin(fase_bajo)
                    fase_bajo = (fase_bajo + paso_bajo) % dos_pi

                val = int(11500 * env * (onda_mel + onda_bajo))
                val = max(-32767, min(32767, val))
                muestras.append(val)

        wf.writeframes(muestras.tobytes())

    return nombre


def responder_nova(texto):
    lim = texto.lower().strip()

    if "me llamo " in lim:
        nombre = texto.lower().split("me llamo ", 1)[-1].strip().split()[0].capitalize()
        memoria["usuario_nombre"] = nombre
        guardar_memoria(memoria)
        return {"texto": f"¡Listo {nombre}! Ya te guardé en la memoria web."}

    if any(k in lim for k in ["como me llamo", "cómo me llamo", "quien soy", "quién soy"]):
        return {"texto": f"Sos {memoria.get('usuario_nombre', 'todavía sin nombre guardado')}."}

    if any(k in lim for k in ["recorda que ", "recordá que ", "acordate que "]):
        for m in ["recorda que ", "recordá que ", "acordate que "]:
            if m in lim:
                dato = texto[lim.find(m) + len(m):].strip()
                if dato:
                    memoria["recuerdos"].append(dato)
                    guardar_memoria(memoria)
                    return {"texto": f"Guardé el recuerdo: {dato}"}

    if any(k in lim for k in ["recuerdos", "que te acordas", "qué te acordás", "me recuerdas", "me recordás"]):
        recs = memoria.get("recuerdos", [])
        if recs:
            return {"texto": "Recuerdos:\n• " + "\n• ".join(recs)}
        return {"texto": "No tenés recuerdos guardados todavía."}

    if any(k in lim for k in ["video", "animacion", "animación", "gif"]):
        archivo = generar_gif_web(texto)
        if archivo:
            return {"texto": "Acá tenés tu animación:", "media_url": f"/archivos/{archivo}", "tipo": "gif"}
        return {"texto": "Instalemos 'pillow' para generar animaciones."}

    if any(k in lim for k in ["imagen", "foto", "dibujo", "paisaje", "lluvia", "oso"]):
        archivo = generar_imagen_web(texto)
        if archivo:
            return {"texto": "Acá tenés tu imagen:", "media_url": f"/archivos/{archivo}", "tipo": "img"}
        return {"texto": "Instalemos 'pillow' para generar imágenes."}

    if any(k in lim for k in ["cancion", "canción", "melodia", "melodía"]):
        archivo = generar_wav_web(es_cancion=True)
        return {
            "texto": "Canción generada (duración: 2 minutos):",
            "media_url": f"/archivos/{archivo}",
            "tipo": "audio"
        }

    if any(k in lim for k in ["sonido", "audio", "tono"]):
        archivo = generar_wav_web(es_cancion=False)
        return {"texto": "Audio generado:", "media_url": f"/archivos/{archivo}", "tipo": "audio"}

    if "buscar " in lim or "busca " in lim:
        q = texto.split(" ", 1)[-1].strip()
        url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)
        return {"texto": f"Resultado de búsqueda: {q}", "link_url": url, "link_label": "Abrir búsqueda en Google"}

    if any(k in lim for k in ["que hora", "qué hora"]):
        return {"texto": "Son las " + datetime.now().strftime("%H:%M")}

    return {
        "texto": (
            "Soy Nova Web. Probá escribir:\n"
            "• 'me llamo Yamil'\n"
            "• 'recorda que comprar yerba'\n"
            "• 'haceme una cancion'\n"
            "• 'crea un sonido'\n"
            "• 'crea una imagen de lluvia'\n"
            "• 'crea un video animado'\n"
            "• 'buscar noticias de hoy'"
        )
    }


HTML_PAGINA = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Nova IA Web</title>
  <style>
    * { box-sizing: border-box; font-family: Arial, sans-serif; }
    body { margin: 0; background: #0f1117; color: #f5f5f5; display: flex; flex-direction: column; height: 100vh; }
    header { background: #181c26; padding: 14px 16px; border-bottom: 1px solid #2a3040; font-weight: bold; color: #ffd700; }
    #chat { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
    .msg { max-width: 85%; padding: 10px 13px; border-radius: 12px; white-space: pre-line; line-height: 1.4; }
    .vos { align-self: flex-end; background: #2563eb; color: #fff; }
    .nova { align-self: flex-start; background: #1e2433; border: 1px solid #2f374d; }
    .media { margin-top: 8px; max-width: 100%; border-radius: 8px; display: block; }
    a.btn-link { display: inline-block; margin-top: 8px; color: #ffd700; text-decoration: underline; }
    form { display: flex; gap: 8px; padding: 10px; background: #181c26; border-top: 1px solid #2a3040; }
    input { flex: 1; padding: 12px; border-radius: 8px; border: 1px solid #333b52; background: #11151f; color: #fff; font-size: 15px; }
    button { padding: 12px 18px; border: none; border-radius: 8px; background: #ffd700; color: #000; font-weight: bold; cursor: pointer; }
  </style>
</head>
<body>
  <header>NOVA — Asistente Web</header>
  <div id="chat">
    <div class="msg nova">¡Hola! Ya podés hablar con Nova desde el navegador.</div>
  </div>
  <form id="form-chat">
    <input id="txt" type="text" placeholder="Escribí un mensaje para Nova..." autocomplete="off" />
    <button type="submit">Enviar</button>
  </form>
  <script>
    const chat = document.getElementById("chat");
    const form = document.getElementById("form-chat");
    const input = document.getElementById("txt");

    function agregarBurbuja(autor, data) {
      const div = document.createElement("div");
      div.className = "msg " + (autor === "vos" ? "vos" : "nova");
      div.textContent = data.texto || "";

      if (data.media_url && (data.tipo === "img" || data.tipo === "gif")) {
        const img = document.createElement("img");
        img.src = data.media_url;
        img.className = "media";
        div.appendChild(img);
      } else if (data.media_url && data.tipo === "audio") {
        const aud = document.createElement("audio");
        aud.src = data.media_url;
        aud.controls = true;
        aud.className = "media";
        div.appendChild(aud);
      }

      if (data.link_url) {
        const a = document.createElement("a");
        a.href = data.link_url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.className = "btn-link";
        a.textContent = data.link_label || "Abrir enlace";
        div.appendChild(a);
      }

      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const mensaje = input.value.trim();
      if (!mensaje) return;
      input.value = "";
      agregarBurbuja("vos", { texto: mensaje });

      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje })
      });
      const data = await res.json();
      agregarBurbuja("nova", data);
    });
  </script>
</body>
</html>
"""


@app.route("/")
def inicio():
    return render_template_string(HTML_PAGINA)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    cuerpo = request.get_json(silent=True) or {}
    mensaje = (cuerpo.get("mensaje") or "").strip()
    if not mensaje:
        return jsonify({"texto": "Escribí algo primero."})
    return jsonify(responder_nova(mensaje))


@app.route("/archivos/<nombre>")
def archivos(nombre):
    return send_from_directory(CARPETA_SALIDA, nombre)


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=puerto, debug=False)


