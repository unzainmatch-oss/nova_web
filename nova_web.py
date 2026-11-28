import os
import urllib.parse
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)


def buscar__largo(q, solo_largas=False, min_segundos=3000):
    """
    Busca videos en instancias de Piped.
    Si solo_largas=True, filtra videos con duración >= min_segundos (3000s = 50 min).
    Retorna: (video_id, titulo, etiqueta) o (None, None, None).
    """
    if not q or not q.strip():
        return None, None, None

    servidores = [
        "https://pipedapi.kavin.rocks/search?q={}&filter=videos",
        "https://pipedapi.adminforge.de/search?q={}&filter=videos",
        "https://api.piped.private.coffee/search?q={}&filter=videos",
    ]

    consulta_codificada = urllib.parse.quote(q.strip())

    for url_template in servidores:
        try:
            url = url_template.format(consulta_codificada)
            r = requests.get(url, timeout=10)
            if r.status_code != 200:
                continue

            data = r.json()
            items = data.get("items", [])[:25]
            filtrados = []

            for it in items:
                if not isinstance(it, dict) or it.get("type") != "stream":
                    continue

                dur = it.get("duration") or 0
                if not isinstance(dur, (int, float)):
                    dur = 0

                if solo_largas and dur < min_segundos:
                    continue

                raw_url = it.get("url", "")
                if not raw_url:
                    continue

                if "v=" in raw_url:
                    vid = raw_url.split("v=")[-1].split("&")[0]
                else:
                    vid = raw_url.strip("/").split("/")[-1]

                if not vid:
                    continue

                titulo = it.get("title") or "Sin título"
                filtrados.append((vid, titulo, int(dur)))

            if filtrados:
                filtrados.sort(key=lambda x: x[2], reverse=True)
                mejor_vid, mejor_titulo, mejor_dur = filtrados[0]
                minutos = mejor_dur // 60
                etiqueta = f"NEON {minutos}min Seguro"
                return mejor_vid, mejor_titulo, etiqueta

        except (requests.RequestException, ValueError, KeyError):
            continue

    return None, None, None


def respuesta_razonamiento_cerebral():
    """
    Respuesta estructurada cuando se pide mejorar la programación para pensar
    y razonar de forma más profunda y similar a un cerebro humano.
    """
    return (
        "Para que piense y razone más como un cerebro real, la mejora no es solo responder rápido, "
        "sino procesar en capas antes de hablar:\n"
        "1. Comprensión y contexto: separar qué se pide exactamente, qué se da por supuesto y qué falta.\n"
        "2. Descomposición del problema: partir lo complejo en pasos chicos y ordenados.\n"
        "3. Generación y contraste de hipótesis: pensar más de una explicación o solución y comparar pros/contras.\n"
        "4. Autocrítica y verificación: revisar si hay contradicciones, saltos lógicos o errores antes de concluir.\n"
        "5. Memoria y aprendizaje: guardar solo lo útil y conectar ideas nuevas con lo que ya sabés.\n\n"
        "Si querés, lo aplicamos directo en código usando cadena de pensamiento interna, "
        "verificación de pasos y memoria estructurada."
    )


def ia_mejorada(prompt, memoria=None):
    """
    Envía el prompt a Pollinations con un razonamiento tipo 'cerebro real':
    analiza intención, descompone el problema, evalúa alternativas y verifica coherencia.
    """
    memoria_texto = memoria if memoria else "Sin memoria previa."

    system_prompt = (
        "Sos Nova, creada por Yamil. "
        f"Memoria actual: {memoria_texto}. "
        "Tu forma de pensar y razonar debe imitar un razonamiento humano profundo y ordenado: "
        "1) Entendé la intención real y el contexto antes de responder. "
        "2) Descomponé el problema paso a paso, evaluando causas, consecuencias y alternativas. "
        "3) Chequeá internamente que tu conclusión sea lógica, coherente y no contradiga datos previos. "
        "4) Si el usuario pide una película completa o larga, indicá que se priorizan resultados de más de 50 minutos (>3000s). "
        "5) Si te piden código o mejoras, entregá respuestas claras, completas y útiles. "
        "Respondé en español argentino (voseo), de forma natural y directa."
    )

    messages = [{"role": "system", "content": system_prompt}]

    if isinstance(memoria, list):
        for msg in memoria[-8:]:
            if isinstance(msg, dict) and "role" in msg and "content" in msg:
                messages.append({"role": msg["role"], "content": str(msg["content"])})

    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": "openai",
        "messages": messages,
    }

    for _ in range(2):
        try:
            r = requests.post(
                "https://text.pollinations.ai/openai",
                json=payload,
                timeout=25,
            )
            if r.status_code == 200:
                data = r.json()
                choices = data.get("choices", [])
                if choices and "message" in choices[0]:
                    contenido = choices[0]["message"].get("content", "")
                    if contenido:
                        return contenido.strip()
        except (requests.RequestException, ValueError, KeyError):
            continue

    return "Che, hubo un corte momentáneo con el motor de IA. Probá mandar el mensaje de nuevo."


HTML_PAGE = """
<!DOCTYPE html>
<html lang="es-AR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, viewport-fit=cover" />
  <title>Nova</title>
  <style>
    :root {
      --bg-dark: #070510;
      --panel-bg: rgba(18, 12, 34, 0.92);
      --neon-purple: #9d4edd;
      --neon-cyan: #00f5d4;
      --text-main: #f4f1ff;
      --text-muted: #b8b0d8;
      --bubble-bot: #161029;
      --bubble-user: #6d28d9;
      --border-soft: rgba(157, 78, 221, 0.35);
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    html, body {
      width: 100%;
      height: 100dvh;
      overflow: hidden;
      background: radial-gradient(circle at top, #170b33 0%, var(--bg-dark) 70%);
      color: var(--text-main);
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      -webkit-tap-highlight-color: transparent;
    }

    .app-shell {
      width: 100%;
      max-width: 720px;
      height: 100dvh;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      padding: 10px 12px env(safe-area-inset-bottom, 10px);
      gap: 10px;
    }

    .topbar {
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 10px 12px;
      border-radius: 14px;
      background: var(--panel-bg);
      border: 1px solid var(--border-soft);
      min-width: 0;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
    }

    .brand-title {
      font-size: 0.98rem;
      font-weight: 700;
      letter-spacing: 0.4px;
      color: var(--neon-cyan);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .btn-reset {
      flex-shrink: 0;
      background: rgba(157, 78, 221, 0.16);
      color: var(--text-main);
      border: 1px solid rgba(157, 78, 221, 0.5);
      border-radius: 10px;
      padding: 6px 10px;
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
    }

    .chat-area {
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      overflow-x: hidden;
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding: 4px 2px;
      scroll-behavior: smooth;
    }

    .msg-row {
      display: flex;
      width: 100%;
      min-width: 0;
    }

    .msg-row.bot {
      justify-content: flex-start;
    }

    .msg-row.user {
      justify-content: flex-end;
    }

    .bubble {
      max-width: 88%;
      min-width: 0;
      padding: 10px 13px;
      border-radius: 15px;
      font-size: 0.92rem;
      line-height: 1.42;
      word-wrap: break-word;
      overflow-wrap: anywhere;
      white-space: pre-wrap;
    }

    .msg-row.bot .bubble {
      background: var(--bubble-bot);
      border: 1px solid rgba(157, 78, 221, 0.4);
      border-bottom-left-radius: 4px;
    }

    .msg-row.user .bubble {
      background: var(--bubble-user);
      color: #ffffff;
      border-bottom-right-radius: 4px;
    }

    .video-card {
      margin-top: 8px;
      padding: 8px 10px;
      border-radius: 10px;
      background: rgba(0, 245, 212, 0.08);
      border: 1px solid rgba(0, 245, 212, 0.35);
      font-size: 0.82rem;
    }

    .video-card a {
      color: var(--neon-cyan);
      text-decoration: none;
      font-weight: 600;
      display: inline-block;
      margin-top: 4px;
    }

    .composer-wrap {
      flex-shrink: 0;
      display: flex;
      align-items: center;
      gap: 6px;
      width: 100%;
      min-width: 0;
      background: var(--panel-bg);
      border: 1px solid rgba(0, 245, 212, 0.45);
      border-radius: 16px;
      padding: 6px 8px;
    }

    .prompt-input {
      flex: 1;
      min-width: 0;
      width: 100%;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text-main);
      font-size: 0.92rem;
      padding: 6px 4px;
    }

    .prompt-input::placeholder {
      color: var(--text-muted);
      font-size: 0.84rem;
    }

    .icon-btn {
      flex-shrink: 0;
      height: 36px;
      padding: 0 10px;
      border-radius: 11px;
      border: 1px solid rgba(157, 78, 221, 0.55);
      background: rgba(157, 78, 221, 0.2);
      color: var(--text-main);
      font-size: 0.78rem;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }

    .send-btn {
      background: linear-gradient(135deg, #7b2cbf, #00bbf9);
      border: none;
      color: #070510;
      min-width: 38px;
    }

    @media (max-width: 420px) {
      .app-shell {
        padding: 8px 8px env(safe-area-inset-bottom, 8px);
        gap: 8px;
      }

      .bubble {
        max-width: 92%;
        font-size: 0.88rem;
        padding: 9px 11px;
      }

      .icon-btn {
        height: 34px;
        padding: 0 8px;
        font-size: 0.74rem;
      }
    }
  </style>
</head>
<body>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand">
        <span>⚡</span>
        <span class="brand-title">NOVA</span>
      </div>
      <button type="button" class="btn-reset" id="btnReset">Limpiar</button>
    </header>

    <main class="chat-area" id="chatArea">
      <div class="msg-row bot">
        <div class="bubble">Hola soy Nova</div>
      </div>
    </main>

    <form class="composer-wrap" id="chatForm">
      <input
        type="text"
        class="prompt-input"
        id="promptInput"
        placeholder="Escribí un mensaje..."
        autocomplete="off"
      />
      <button type="button" class="icon-btn" id="btnMic" title="Voz">MIC</button>
      <button type="submit" class="icon-btn send-btn" id="btnSend" title="Enviar">&gt;</button>
    </form>
  </div>

  <script>
    const chatArea = document.getElementById("chatArea");
    const chatForm = document.getElementById("chatForm");
    const promptInput = document.getElementById("promptInput");
    const btnReset = document.getElementById("btnReset");
    const btnMic = document.getElementById("btnMic");

    let historial = [];

    function agregarMensaje(texto, quien = "bot", video = null) {
      const row = document.createElement("div");
      row.className = `msg-row ${quien}`;

      const bubble = document.createElement("div");
      bubble.className = "bubble";
      bubble.textContent = texto;

      if (video && video.url) {
        const card = document.createElement("div");
        card.className = "video-card";
        card.innerHTML = `
          <div>🎬 <strong>${video.titulo}</strong> (${video.etiqueta})</div>
          <a href="${video.url}" target="_blank" rel="noopener noreferrer">Abrir video largo →</a>
        `;
        bubble.appendChild(card);
      }

      row.appendChild(bubble);
      chatArea.appendChild(row);
      chatArea.scrollTop = chatArea.scrollHeight;
    }

    btnReset.addEventListener("click", () => {
      historial = [];
      chatArea.innerHTML = "";
      agregarMensaje("Hola soy Nova", "bot");
    });

    chatForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const texto = promptInput.value.trim();
      if (!texto) return;

      agregarMensaje(texto, "user");
      historial.push({ role: "user", content: texto });
      promptInput.value = "";

      const loadingRow = document.createElement("div");
      loadingRow.className = "msg-row bot";
      loadingRow.innerHTML = `<div class="bubble">Pensando...</div>`;
      chatArea.appendChild(loadingRow);
      chatArea.scrollTop = chatArea.scrollHeight;

      try {
        const res = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            prompt: texto,
            memoria: historial.slice(-8)
          })
        });
        const data = await res.json();
        loadingRow.remove();

        if (data.ok) {
          agregarMensaje(data.respuesta, "bot", data.video || null);
          historial.push({ role: "assistant", content: data.respuesta });
        } else {
          agregarMensaje(data.error || "Hubo un problema al procesar el mensaje.", "bot");
        }
      } catch (err) {
        loadingRow.remove();
        agregarMensaje("Error de conexión con el servidor.", "bot");
      }
    });

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const recog = new SpeechRecognition();
      recog.lang = "es-AR";
      btnMic.addEventListener("click", () => {
        recog.start();
      });
      recog.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        promptInput.value = transcript;
        promptInput.focus();
      };
    } else {
      btnMic.addEventListener("click", () => {
        agregarMensaje("Tu navegador no soporta dictado por voz en este momento.", "bot");
      });
    }
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or data.get("message") or "").strip()
    memoria = data.get("memoria", "")

    if not prompt:
        return jsonify({"ok": False, "error": "Escribí un mensaje primero."}), 400

    q_lower = prompt.lower()

    # Si pide mejorar su programación para pensar / razonar mejor como cerebro real
    pide_mejora_razonamiento = (
        ("mejorar" in q_lower or "mejora" in q_lower or "programacion" in q_lower or "programación" in q_lower)
        and ("razonamiento" in q_lower or "razonar" in q_lower or "pensar" in q_lower or "cerebro" in q_lower)
    )

    if pide_mejora_razonamiento:
        return jsonify(
            {
                "ok": True,
                "respuesta": respuesta_razonamiento_cerebral(),
                "video": None,
            }
        )

    pide_larga = any(
        frase in q_lower
        for frase in [
            "pelicula completa",
            "película completa",
            "peli completa",
            "pelicula larga",
            "película larga",
            "peli larga",
            "mas de 50 min",
            "más de 50 min",
        ]
    )

    video_info = None
    if pide_larga:
        termino = prompt
        for palabra in [
            "pelicula completa",
            "película completa",
            "peli completa",
            "pelicula larga",
            "película larga",
            "peli larga",
            "larga",
            "completa",
        ]:
            termino = termino.replace(palabra, "").replace(palabra.capitalize(), "")
        termino = " ".join(termino.split()).strip() or prompt

        vid, titulo, etiqueta = buscar__largo(termino, solo_largas=True, min_segundos=3000)
        if vid:
            video_info = {
                "id": vid,
                "titulo": titulo,
                "etiqueta": etiqueta,
                "url": f"https://www.youtube.com/watch?v={vid}",
            }

    respuesta_ia = ia_mejorada(prompt, memoria=memoria)

    return jsonify(
        {
            "ok": True,
            "respuesta": respuesta_ia,
            "video": video_info,
        }
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)