import os, base64, io, random, re, secrets, hmac, hashlib, time, sqlite3, statistics, math, ast, threading
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template_string
import requests
from google import genai
from google.genai import types

app = Flask(__name__)

ZONA_AR = ZoneInfo("America/Argentina/Buenos_Aires")
DB_PATH = os.environ.get("NOVA_DB_PATH", "nova_notas.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id TEXT NOT NULL,
                contenido TEXT NOT NULL,
                creado_en TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()

init_db()

def obtener_hora_local():
    ahora = datetime.now(ZONA_AR)
    return f"Fecha y hora actual (America/Argentina/Buenos_Aires): {ahora.strftime('%d/%m/%Y %H:%M:%S')}."

def gestionar_notas(prompt_usuario, usuario_id):
    t = prompt_usuario.strip()
    tl = t.lower()

    patrones_guardar = (
        r"^(?:anota|anotá|guarda|guardá|recuérdame|recuerdame|recordame|recordá|crea una nota|agrega una nota)\s+(?:que\s+)?(.+)$",
        r"^(?:nota|recordatorio)\s*:\s*(.+)$"
    )
    for pat in patrones_guardar:
        m = re.match(pat, t, flags=re.IGNORECASE)
        if m:
            texto_nota = m.group(1).strip()
            if texto_nota:
                ahora_str = datetime.now(ZONA_AR).strftime("%d/%m/%Y %H:%M")
                conn = sqlite3.connect(DB_PATH)
                try:
                    cur = conn.execute(
                        "INSERT INTO notas (usuario_id, contenido, creado_en) VALUES (?, ?, ?)",
                        (usuario_id, texto_nota, ahora_str)
                    )
                    conn.commit()
                    nid = cur.lastrowid
                finally:
                    conn.close()
                return f"Nota guardada en SQLite con ID #{nid}: '{texto_nota}' ({ahora_str})."

    m_borrar_id = re.match(r"^(?:borra|borrá|elimina|eliminá|quita|quitá)\s+(?:la\s+)?nota\s+#?(\d+)$", tl)
    if m_borrar_id:
        nid = int(m_borrar_id.group(1))
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.execute("DELETE FROM notas WHERE id = ? AND usuario_id = ?", (nid, usuario_id))
            conn.commit()
            borradas = cur.rowcount
        finally:
            conn.close()
        if borradas:
            return f"Nota #{nid} eliminada."
        return f"No se encontró la nota #{nid} para tu clave."

    if any(k in tl for k in ("borra mis notas", "borrá mis notas", "elimina mis notas", "eliminá mis notas", "limpia mis notas")):
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute("DELETE FROM notas WHERE usuario_id = ?", (usuario_id,))
            conn.commit()
        finally:
            conn.close()
        return "Todas tus notas y recordatorios guardados fueron eliminados."

    if any(k in tl for k in ("mis notas", "mis recordatorios", "qué notas tengo", "que notas tengo", "lee mis notas", "ver notas", "ver recordatorios")):
        conn = sqlite3.connect(DB_PATH)
        try:
            filas = conn.execute(
                "SELECT id, contenido, creado_en FROM notas WHERE usuario_id = ? ORDER BY id DESC LIMIT 20",
                (usuario_id,)
            ).fetchall()
        finally:
            conn.close()
        if not filas:
            return "No tienes notas ni recordatorios guardados en SQLite."
        lineas = [f"#{r[0]} ({r[2]}): {r[1]}" for r in filas]
        return "Notas guardadas en SQLite:\n" + "\n".join(lineas)

    return None

def analizar_serie_predictiva(prompt_usuario):
    tl = prompt_usuario.lower()
    gatillos = ("predice", "predecir", "proyecta", "proyectar", "tendencia", "serie", "pronostica", "pronosticar", "regresión", "regresion", "media móvil", "media movil", "analiza")
    if not any(g in tl for g in gatillos):
        return None

    tokens = re.findall(r"(?<![a-zA-Z0-9_])-?\d+(?:[.,]\d+)?", prompt_usuario)
    valores = []
    for tok in tokens:
        try:
            num = float(tok.replace(",", "."))
            if math.isfinite(num):
                valores.append(num)
        except ValueError:
            pass

    if len(valores) < 3:
        return None

    n = len(valores)
    promedio = statistics.mean(valores)
    mediana = statistics.median(valores)
    minimo = min(valores)
    maximo = max(valores)
    desvio = statistics.stdev(valores) if n > 1 else 0.0

    xs = list(range(n))
    x_mean = statistics.mean(xs)
    y_mean = promedio
    denom = sum((x - x_mean) ** 2 for x in xs)
    pendiente = (sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, valores)) / denom) if denom != 0 else 0.0
    intercepto = y_mean - pendiente * x_mean

    proyeccion_lineal = [round(intercepto + pendiente * (n + k), 4) for k in range(3)]

    alpha = 0.4
    ses = valores[0]
    for v in valores[1:]:
        ses = alpha * v + (1.0 - alpha) * ses

    ventana = min(3, n)
    media_movil = round(statistics.mean(valores[-ventana:]), 4)

    if pendiente > 1e-6:
        direccion = "creciente (al alza)"
    elif pendiente < -1e-6:
        direccion = "decreciente (a la baja)"
    else:
        direccion = "estable / plana"

    return (
        f"Análisis predictivo nativo (n={n} puntos): "
        f"valores={valores} | "
        f"promedio={round(promedio, 4)}, mediana={round(mediana, 4)}, "
        f"mínimo={minimo}, máximo={maximo}, desv_estándar={round(desvio, 4)} | "
        f"tendencia={direccion}, pendiente_por_paso={round(pendiente, 4)}, "
        f"media_móvil_{ventana}={media_movil}, "
        f"suavizamiento_exponencial_siguiente={round(ses, 4)}, "
        f"proyección_lineal_3_pasos={proyeccion_lineal}."
    )

_SANDBOX_NAMES = {
    "pi": math.pi,
    "e": math.e,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "fabs": math.fabs,
    "ceil": math.ceil,
    "floor": math.floor,
    "mean": statistics.mean,
    "median": statistics.median,
    "stdev": statistics.stdev,
    "pstdev": statistics.pstdev,
    "variance": statistics.variance,
    "min": min,
    "max": max,
    "abs": abs,
    "round": round,
}

_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b if b != 0 else float("nan"),
    ast.FloorDiv: lambda a, b: a // b if b != 0 else float("nan"),
    ast.Mod: lambda a, b: a % b if b != 0 else float("nan"),
    ast.Pow: lambda a, b: a ** b,
}

_UNARYOPS = {
    ast.UAdd: lambda a: +a,
    ast.USub: lambda a: -a,
}

def _eval_ast_node(node, pasos_restantes):
    if pasos_restantes[0] <= 0:
        raise ValueError("Límite de pasos del sandbox alcanzado")
    pasos_restantes[0] -= 1

    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, pasos_restantes)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in _SANDBOX_NAMES:
            return _SANDBOX_NAMES[node.id]
        raise ValueError(f"Símbolo no permitido: {node.id}")
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARYOPS:
        val = _eval_ast_node(node.operand, pasos_restantes)
        return _UNARYOPS[type(node.op)](val)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        izq = _eval_ast_node(node.left, pasos_restantes)
        der = _eval_ast_node(node.right, pasos_restantes)
        if isinstance(node.op, ast.Pow) and isinstance(der, (int, float)) and abs(der) > 1000:
            raise ValueError("Exponente fuera de rango seguro")
        return _BINOPS[type(node.op)](izq, der)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _SANDBOX_NAMES.get(node.func.id)
        if not callable(fn):
            raise ValueError(f"Función no permitida: {node.func.id}")
        args = [_eval_ast_node(a, pasos_restantes) for a in node.args]
        return fn(*args)
    if isinstance(node, (ast.List, ast.Tuple)):
        if len(node.elts) > 5000:
            raise ValueError("Lista demasiado larga para el sandbox")
        elementos = [_eval_ast_node(e, pasos_restantes) for e in node.elts]
        return elementos if isinstance(node, ast.List) else tuple(elementos)
    raise ValueError("Construcción no permitida en el sandbox")

def _simular_monte_carlo_seguro(prompt_usuario):
    tl = prompt_usuario.lower()
    if not any(k in tl for k in ("simula", "simular", "simulacion", "simulación", "monte carlo")):
        return None

    m_n = re.search(r"(\d{2,6})\s*(?:veces|iteraciones|simulaciones|muestras|intentos|lanzamientos|casos)", tl)
    n_iter = int(m_n.group(1)) if m_n else 10000
    n_iter = max(10, min(n_iter, 50000))

    rng = random.Random(42)
    inicio_t = time.time()
    resultados = []
    es_caminata = any(w in tl for w in ("caminata", "pasos", "trayectoria", "camino"))
    pasos = 30
    m_pasos = re.search(r"(\d{1,4})\s*pasos", tl)
    if m_pasos:
        pasos = max(2, min(int(m_pasos.group(1)), 500))

    for _ in range(n_iter):
        if time.time() - inicio_t > 1.5:
            break
        if es_caminata:
            pos = 0.0
            for _ in range(pasos):
                pos += rng.choice((-1.0, 1.0))
            resultados.append(pos)
        else:
            resultados.append(rng.gauss(100.0, 15.0))

    if not resultados:
        return None

    media = statistics.mean(resultados)
    desvio = statistics.stdev(resultados) if len(resultados) > 1 else 0.0
    return (
        f"Sandbox simulación (n={len(resultados)} muestras, modo={'caminata_' + str(pasos) + '_pasos' if es_caminata else 'normal_100_15'}): "
        f"media={round(media, 4)}, desv_estándar={round(desvio, 4)}, "
        f"mínimo={round(min(resultados), 4)}, máximo={round(max(resultados), 4)}."
    )

def _normalizar_script_pegado(raw):
    txt = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    txt = re.sub(r"^```(?:python|py)?\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s*```$", "", txt)
    txt = txt.strip()

    try:
        ast.parse(txt, mode="exec")
        return txt
    except SyntaxError:
        pass

    partes_semi = re.split(r";(?=(?:[^\"']*[\"'][^\"']*[\"'])*[^\"']*$)", txt)
    expandido = "\n".join(p.strip() for p in partes_semi if p.strip())

    try:
        ast.parse(expandido, mode="exec")
        return expandido
    except SyntaxError:
        pass

    separado = re.sub(
        r"\s+(?=(?:from\s+\S+\s+import\s+|import\s+|def\s+|class\s+|for\s+|while\s+|if\s+|elif\s+|else:|try:|except\b|finally:|return\b|print\s*\(|[a-zA-Z_][a-zA-Z0-9_]*\s*=))",
        "\n",
        expandido
    )
    lineas_out = []
    nivel_indent = 0
    for ln in separado.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith(("elif ", "else:", "except", "finally:")):
            nivel_indent = max(0, nivel_indent - 1)
        lineas_out.append(("    " * nivel_indent) + s)
        if s.endswith(":"):
            nivel_indent += 1
    return "\n".join(lineas_out)

def _extraer_script_python(prompt_usuario):
    m_prefijo_directo = re.match(r"^(?:py|sandbox)\s*:\s*(.+)$", prompt_usuario.strip(), flags=re.DOTALL | re.IGNORECASE)
    if m_prefijo_directo:
        return _normalizar_script_pegado(m_prefijo_directo.group(1))

    m_code = re.search(r"```(?:python|py)?\s*(.*?)```", prompt_usuario, flags=re.DOTALL | re.IGNORECASE)
    if m_code:
        return _normalizar_script_pegado(m_code.group(1))

    tl = prompt_usuario.lower()
    tiene_gatillo = any(
        k in tl for k in (
            "ejecuta este script", "ejecutar este script", "corre este script",
            "correr este script", "prueba este código", "probar este código",
            "prueba este codigo", "probar este codigo", "ejecuta python",
            "script python", "ejecuta ", "corre ", "prueba "
        )
    )
    tiene_sintaxis_py = bool(re.search(r"\b(?:import|from|def|class|for|while|print)\b", prompt_usuario))

    if tiene_gatillo and tiene_sintaxis_py:
        m_pref = re.match(
            r"^(?:puedes\s+|podés\s+|por\s+favor\s+)*(?:ejecuta(?:r)?|corre(?:r)?|prueba(?:r)?|probar)\s+(?:este\s+(?:script|código|codigo)\s*:?\s*|python\s*:?\s*)?",
            prompt_usuario,
            flags=re.IGNORECASE
        )
        cuerpo = prompt_usuario[m_pref.end():].strip() if m_pref else prompt_usuario.strip()
        if ":" in cuerpo and not re.search(r"(?:print|for|if|while|def|class)\s*\(", cuerpo.split(":", 1)[0]):
            tras_dos_puntos = cuerpo.split(":", 1)[1].strip()
            if tras_dos_puntos:
                return _normalizar_script_pegado(tras_dos_puntos)
        if cuerpo:
            return _normalizar_script_pegado(cuerpo)

    return None

def ejecutar_script_libre(prompt_usuario, timeout_seg=2.0, max_salida=2500):
    codigo = _extraer_script_python(prompt_usuario)
    if not codigo:
        return None

    try:
        modulo_ast = ast.parse(codigo, mode="exec")
    except SyntaxError as ex:
        return f"Sandbox script (error de sintaxis en línea {ex.lineno}): {ex.msg}. Código recibido: {codigo[:300]}"

    ultimo_expr = None
    if modulo_ast.body and isinstance(modulo_ast.body[-1], ast.Expr):
        ultimo_expr = ast.Expression(body=modulo_ast.body.pop().value)
        ast.fix_missing_locations(ultimo_expr)
    ast.fix_missing_locations(modulo_ast)

    buf = io.StringIO()
    entorno = {"__builtins__": __builtins__}
    estado = {"valor_final": None, "error": None, "terminado": False}

    def _correr():
        old_out = None
        try:
            import sys
            old_out = sys.stdout
            sys.stdout = buf
            exec(compile(modulo_ast, "<sandbox_nova>", "exec"), entorno)
            if ultimo_expr is not None:
                estado["valor_final"] = eval(compile(ultimo_expr, "<sandbox_nova_expr>", "eval"), entorno)
            estado["terminado"] = True
        except Exception as ex:
            estado["error"] = f"{type(ex).__name__}: {ex}"
            estado["terminado"] = True
        finally:
            if old_out is not None:
                try:
                    import sys
                    sys.stdout = old_out
                except Exception:
                    pass

    hilo = threading.Thread(target=_correr, daemon=True)
    hilo.start()
    hilo.join(timeout=timeout_seg)

    salida = buf.getvalue()
    if len(salida) > max_salida:
        salida = salida[:max_salida] + "\n...[salida truncada por límite de caracteres]"

    if not estado["terminado"]:
        msg = f"Sandbox script: tiempo límite de {timeout_seg}s excedido (posible bucle largo o bloqueo)."
        if salida.strip():
            msg += f"\nSalida parcial:\n{salida.strip()}"
        return msg

    if estado["error"]:
        msg = f"Sandbox script error ({estado['error']})."
        if salida.strip():
            msg += f"\nSalida previa:\n{salida.strip()}"
        return msg

    partes = ["Sandbox script ejecutado (importaciones libres, límite 2s):"]
    if salida.strip():
        partes.append(f"Salida:\n{salida.strip()}")
    if estado["valor_final"] is not None:
        val_str = str(estado["valor_final"])
        if len(val_str) > 800:
            val_str = val_str[:800] + "..."
        partes.append(f"Resultado final: {val_str}")
    if len(partes) == 1:
        partes.append("Ejecutado sin salida impresa ni valor de retorno.")
    return "\n".join(partes)

def ejecutar_sandbox_seguro(prompt_usuario):
    script_res = ejecutar_script_libre(prompt_usuario)
    if script_res:
        return script_res

    sim = _simular_monte_carlo_seguro(prompt_usuario)
    if sim:
        return sim

    tl = prompt_usuario.lower()
    if not any(k in tl for k in ("calcula", "calcular", "resuelve", "resolver", "sandbox", "evalúa", "evalua", "fórmula", "formula")):
        return None

    candidato = None
    if ":" in prompt_usuario:
        candidato = prompt_usuario.split(":", 1)[1].strip()
    elif "=" in prompt_usuario and not any(op in prompt_usuario for op in ("==", "!=", "<=", ">=")):
        partes = prompt_usuario.split("=", 1)
        candidato = partes[1].strip() or partes[0].strip()
    else:
        m = re.search(r"(?:calcula(?:r)?|resuelve|resolver|evalua(?:r)?|evalúa(?:r)?|sandbox)\s+(?:la\s+fórmula\s+|la\s+formula\s+|de\s+)?(.+)$", prompt_usuario, flags=re.IGNORECASE)
        if m:
            candidato = m.group(1).strip(" ?¿!.")

    if not candidato or len(candidato) > 200:
        return None

    expr = candidato.replace("^", "**").replace(",", ".")
    if not re.fullmatch(r"[0-9a-zA-Z_+\-*/().\s*]+", expr):
        return None

    try:
        arbol = ast.parse(expr, mode="eval")
        pasos = [2500]
        val = _eval_ast_node(arbol, pasos)
        if isinstance(val, float) and not math.isfinite(val):
            return "Sandbox cálculo: resultado no finito (división por cero o desborde)."
        return f"Sandbox cálculo exacto: expresión='{expr}' -> resultado={round(val, 6) if isinstance(val, float) else val}."
    except Exception as ex:
        return f"Sandbox cálculo: no se pudo evaluar '{expr}' de forma segura ({type(ex).__name__})."

HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova V32</title>
<style>
body{background:#0f1115;color:#e2e8f0;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#181b22;border-bottom:1px solid #2a3441;position:sticky;top:0;z-index:10}
.header b{color:#e2e8f0}
.tools{display:flex;gap:8px;padding:8px;background:#181b22;border-bottom:1px solid #2a3441}
.tool-btn{background:#1a212b;border:1px solid #2a3441;color:#e2e8f0;padding:8px 16px;border-radius:20px;cursor:pointer}
.tool-btn:hover{border-color:#3b82f6}
.chat{padding:10px;padding-bottom:130px}
.msg{max-width:96%;padding:10px;border-radius:16px;margin:8px 0;white-space:pre-wrap;word-wrap:break-word}
.user{background:#1e293b;color:#e2e8f0;margin-left:auto;border:1px solid #334155}
.bot{background:#1a212b;color:#e2e8f0;border:1px solid #2a3441}
.thinking{color:#94a3b8;border:1px solid #3b82f6;animation:pulso 1.2s ease-in-out infinite}
.dots::after{content:'';animation:puntos 1.2s steps(4,end) infinite}
@keyframes puntos{0%{content:''}25%{content:'.'}50%{content:'..'}75%{content:'...'}100%{content:''}}
@keyframes pulso{0%,100%{box-shadow:0 0 4px rgba(59,130,246,0.2)}50%{box-shadow:0 0 12px rgba(59,130,246,0.5)}}
.video-wrap{width:100%;aspect-ratio:16/9;background:#0f1115;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe{width:100%;height:100%;border:none}
.mini-btn{background:#181b22;border:1px solid #3b82f6;color:#e2e8f0;padding:6px 12px;border-radius:10px;cursor:pointer}
.netflix-card{position:relative;width:100%;height:230px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #2a3441}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(15,17,21,0.85), transparent)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:68px;height:68px;background:rgba(59,130,246,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:32px;border:3px solid #e2e8f0}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#0f1115;z-index:9999;overflow-y:auto}
.cine-top{height:80px;background:#181b22;display:flex;align-items:center;justify-content:center;border-bottom:1px solid #2a3441}
.bulb-btn{width:70px;height:70px;background:#1a212b;border:3px solid #2a3441;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;opacity:0.6;box-shadow:none;cursor:pointer;transition:all 0.2s ease}
.bulb-btn.encendido{border-color:#3b82f6;opacity:1;box-shadow:0 0 18px rgba(59,130,246,0.7)}
.cine-video-wrap{width:100%;aspect-ratio:16/9;background:#0f1115}
.cine-video-wrap iframe{width:100%;height:100%;border:none}
.cine-info{padding:14px;background:#181b22}
.cine-title{color:#e2e8f0;font-weight:bold;font-size:18px;margin-bottom:12px;text-transform:lowercase}
.cine-btn{width:200px;padding:10px;border-radius:20px;border:1px solid #3b82f6;font-weight:bold;margin-bottom:10px;display:block;text-align:center;cursor:pointer}
.cine-btn-blue{background:#3b82f6;color:#e2e8f0}
.cine-btn-pink{background:#1e293b;color:#e2e8f0}
.cine-box{margin-top:14px;padding:16px;border-radius:16px;background:#1a212b;border:1px solid #2a3441}
.cine-box-tag{font-size:12px;font-weight:bold;letter-spacing:1px;color:#3b82f6;margin-bottom:6px}
.cine-box-sub{font-size:14px;color:#94a3b8}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#181b22;border-top:1px solid #2a3441}
input[type=text]{flex:1;background:#1a212b;border:1px solid #2a3441;border-radius:12px;padding:10px;color:#e2e8f0}
input[type=text]:focus{outline:none;border-color:#3b82f6}
.time{font-size:11px;color:#94a3b8;text-align:right;margin-top:4px}
</style></head><body>
<div class="header"><b>NOVA V32</b><button style="background:#3b82f6;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0;cursor:pointer" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);localStorage.setItem('novamodo','chat');location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay"><div class="cine-top"><div class="bulb-btn" id="bulbBtn" onclick="prenderYSalir()">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div><div class="cine-info"><div class="cine-title" id="cineTitle">pete vs vengadores</div><div class="cine-btn cine-btn-blue">🎬 CINE</div><div class="cine-btn cine-btn-pink" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">⛶ LLENO</div><div class="cine-box"><div class="cine-box-tag">⚡ MODO CINE ACTIVO</div><div class="cine-box-sub" id="cineSub">Toca la bombilla arriba para volver al chat.</div></div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 14px;border:none;cursor:pointer">📷</button><input id="txt" type="text" placeholder="Buscar..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 16px;border:none;cursor:pointer">></button></div>
<script>
let archivoBase64=null, modo=localStorage.getItem('novamodo')||'chat', historial=[];
try{ historial=JSON.parse(localStorage.getItem('hist')||'[]'); }catch(e){ historial=[]; }
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function limpiarTexto(t){
  return String(t || '')
    .replace(/\\$\\$/g, '')
    .replace(/\\$/g, '')
    .replace(/\\\\frac\\{([^{}]+)\\}\\{([^{}]+)\\}/g, '($1 / $2)')
    .replace(/\\\\sqrt\\{([^{}]+)\\}/g, 'sqrt($1)')
    .replace(/\\\\text\\{([^{}]+)\\}/g, '$1')
    .replace(/\\\\[a-zA-Z]+/g, '')
    .replace(/[{}]/g, '')
    .replace(/\\*\\*(.*?)\\*\\*/g, '$1')
    .replace(/^\\s*\\*\\s+/gm, '• ')
    .replace(/\\*/g, '');
}
function setTool(t){
  modo=t;
  localStorage.setItem('novamodo',t);
  const aviso = t==='chat' ? 'Modo chat (scripts Python con py: o sandbox:)' : 'Modo '+t;
  addMsg(aviso,'bot',null,null,null,null,false);
}
function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg('Foto cargada','user',null,null,e.target.result); }; r.readAsDataURL(f); }
function openCine(id,title){ document.getElementById('bulbBtn').classList.remove('encendido'); document.getElementById('cineTitle').innerText=title||'pete vs vengadores'; document.getElementById('cineSub').innerText='Reproduciendo: '+(title||'pete vs vengadores'); document.getElementById('cinePlayer').innerHTML='<iframe src="[https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&hl=es&modestbranding=1&rel=0](https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&hl=es&modestbranding=1&rel=0)" allowfullscreen></iframe>'; document.getElementById('cinemaOverlay').style.display='block'; document.body.style.overflow='hidden'; }
function prenderYSalir(){ document.getElementById('bulbBtn').classList.add('encendido'); setTimeout(closeCine, 220); }
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.body.style.overflow='auto'; }
function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true){
  ts=ts||Date.now();
  const textoLimpio=limpiarTexto(text);
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=textoLimpio; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; w.innerHTML='<iframe src="[https://www.youtube-nocookie.com/embed/'+videoId+'?hl=es&modestbranding=1&rel=0](https://www.youtube-nocookie.com/embed/'+videoId+'?hl=es&modestbranding=1&rel=0)"></iframe>'; d.appendChild(w); const a=document.createElement('div'); a.style.display='flex'; a.style.gap='8px'; a.style.marginTop='8px'; a.innerHTML='<button class="mini-btn" onclick="openCine(\\''+videoId+'\\',\\''+textoLimpio.replace(/'/g,'')+'\\')">🎬 CINE</button><button class="mini-btn" onclick="this.closest(\\'.msg\\').querySelector(\\'.video-wrap\\').requestFullscreen()">⛶ LLENO</button>'; d.appendChild(a); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="[https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg](https://img.youtube.com/vi/'+v.id+'/hqdefault.jpg)"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>'; c.onclick=()=>openCine(v.id, v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im); }
  const hh=document.createElement('div'); hh.className='time'; hh.innerText=hora(ts); d.appendChild(hh);
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
  if(persistir){ mensajes.push({text:textoLimpio,who:who,videoId:videoId,videos:videos,hasImg:!!img,ts:ts}); guardar(); }
}
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return;
  let headers={'Content-Type':'application/json'};
  if(modo==='chat'){
    let k=(localStorage.getItem('novakey')||'').trim();
    if(!k){ k=(window.prompt('Pega tu clave Nova (empieza con nova-)')||'').trim(); if(!k){ addMsg('Para chatear necesitas una clave Nova.','bot'); return; } localStorage.setItem('novakey',k); }
    headers['x-api-key']=k;
  }
  addMsg(t||'Generar','user',null,null,archivoBase64);
  document.getElementById('txt').value='';
  let e=modo==='vikingo'?'/api/generate':(modo==='chat'?'/api/chat':'/api/youtube');
  const th=document.createElement('div'); th.className='msg bot thinking'; th.innerHTML='Nova está pensando<span class="dots"></span>';
  document.getElementById('chat').appendChild(th); window.scrollTo(0,document.body.scrollHeight);
  try{
    const r=await fetch(e,{method:'POST',headers:headers,body:JSON.stringify({prompt:t,image:archivoBase64,history:(modo==='chat'?historial:[])})});
    const data=await r.json();
    th.remove();
    if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null);
    if(modo==='chat' && r.ok && data.text && !data.text.startsWith('Error')){
      historial.push({role:'user',text:t},{role:'model',text:data.text});
      historial=historial.slice(-20);
      localStorage.setItem('hist',JSON.stringify(historial));
    }
  }catch(err){ th.remove(); addMsg('El servidor está despertando o tardó mucho. Espera unos segundos y vuelve a intentar.','bot'); }
  archivoBase64=null;
}
window.onload=()=>{
  try{ localStorage.removeItem('chat'); }catch(e){}
  if(mensajes.length===0){
    addMsg('Hola señor, como esta hoy','bot',null,null,null,null,false);
  }
  mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?'  📷 (imagen)':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false));
};
</script></body></html>
"""

def buscar_youtube(q):
    try:
        url=f"[https://www.youtube.com/results?search_query=](https://www.youtube.com/results?search_query=){requests.utils.quote(q)}"
        r=requests.get(url, timeout=10, headers={"User-Agent":"Mozilla/5.0"})
        ids=re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text)
        uniq=[]; s=set()
        for i in ids:
            if i not in s:
                s.add(i); uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i,"title":q} for i in uniq]
    except:
        return []

def generar_imagen_vikingo(p):
    prompt_img = (p or "vikingo").strip() or "vikingo"
    try:
        url = f"[https://image.pollinations.ai/prompt/](https://image.pollinations.ai/prompt/){requests.utils.quote(prompt_img+', viking cinematic')}?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200 and len(r.content) > 5000:
            b64 = f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}"
            return {"text": f"Vikingo: {prompt_img}", "image": b64}
    except Exception:
        pass
    return {"text": f"Vikingo: {prompt_img}", "image": None}

def resolver_youtube_desde_prompt(prompt):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        return {"text": "Reproduciendo", "videoId": m.group(1)}
    if prompt.strip() != "":
        res = buscar_youtube(prompt)
        if res:
            return {"text": f"{len(res)} videos", "videos": res}
    return {"text": "Escribi que buscar"}

def detectar_comando_chat(prompt):
    t = prompt.strip()
    tl = t.lower()

    m_url = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", t)
    if m_url:
        return ("youtube", m_url.group(1))

    if "youtube" in tl or "un video" in tl or "videos de" in tl or "video de" in tl:
        limpio = re.sub(
            r"^(?:puedes\s+|podés\s+|podes\s+|me\s+puedes\s+|me\s+podés\s+|por\s+favor\s+)*"
            r"(?:busca(?:r)?\s+(?:en\s+)?youtube(?:\s+(?:a|los\s+videos?\s+(?:de|sobre)|videos?\s+(?:de|sobre)|de|sobre))?|"
            r"youtube(?:\s+(?:a|videos?\s+(?:de|sobre)|de|sobre))?|"
            r"pon(?:er)?\s+(?:un\s+)?video(?:\s+(?:de|sobre))?|"
            r"busca(?:r)?\s+(?:un\s+)?video(?:\s+(?:de|sobre))?)",
            "",
            tl
        ).strip(" ?¿!.")
        limpio = limpio.replace(" en youtube", "").strip()
        if limpio:
            return ("youtube", limpio)

    if any(k in tl for k in ("genera una imagen", "generá una imagen", "crea una imagen", "creá una imagen", "dibuja ", "dibujá ", "imagen de ", "vikingo")):
        limpio_img = re.sub(
            r"^(?:puedes\s+|podés\s+|por\s+favor\s+)*"
            r"(?:genera(?:r)?\s+(?:una\s+)?imagen(?:\s+(?:de|con|sobre))?|"
            r"crea(?:r)?\s+(?:una\s+)?imagen(?:\s+(?:de|con|sobre))?|"
            r"dibuja(?:r)?(?:\s+(?:un|una|a))?|"
            r"imagen\s+(?:de|con|sobre)|"
            r"vikingo(?:\s+(?:de|con|sobre))?)",
            "",
            tl
        ).strip(" ?¿!.")
        return ("imagen", limpio_img or "vikingo")

    return (None, None)

CLIMA_CODIGOS = {
    0: "despejado",
    1: "mayormente despejado",
    2: "parcialmente nublado",
    3: "nublado",
    45: "niebla",
    48: "niebla con escarcha",
    51: "llovizna ligera",
    53: "llovizna moderada",
    55: "llovizna intensa",
    61: "lluvia débil",
    63: "lluvia moderada",
    65: "lluvia fuerte",
    80: "chubascos ligeros",
    81: "chubascos moderados",
    82: "chubascos fuertes",
    95: "tormenta eléctrica"
}

_CLIMA_CACHE = {}
CACHE_TTL_SEGUNDOS = 600

def _resolver_ubicacion(texto):
    m = re.search(r"\b(?:en|de|para)\s+([a-záéíóúñü\s]{2,30})$", texto.lower().strip())
    if m:
        candidato = re.sub(r"[?.!,]+$", "", m.group(1)).strip()
        if candidato and candidato not in ("el clima", "clima", "hoy", "ahora", "mi ciudad", "aca", "acá", "aquí", "aqui"):
            try:
                g = requests.get(
                    f"[https://geocoding-api.open-meteo.com/v1/search?name=](https://geocoding-api.open-meteo.com/v1/search?name=){requests.utils.quote(candidato)}&count=1&language=es",
                    timeout=6,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; NovaV32/1.0)"}
                )
                resultados = (g.json() or {}).get("results") or []
                if resultados:
                    item = resultados[0]
                    nombre = item.get("name", candidato)
                    pais = item.get("country_code", "")
                    etiqueta = f"{nombre}, {pais}" if pais else nombre
                    return float(item["latitude"]), float(item["longitude"]), etiqueta
            except Exception:
                pass
    return -26.1849, -58.1731, "Formosa, AR"

def _clima_respaldo_wttr(lugar):
    try:
        ciudad = lugar.split(",")[0].strip()
        url = f"[https://wttr.in/](https://wttr.in/){requests.utils.quote(ciudad)}?format=j1"
        r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0 (compatible; NovaV32/1.0)"})
        r.raise_for_status()
        cur = ((r.json() or {}).get("current_condition") or [{}])[0]
        desc = (((cur.get("lang_es") or cur.get("weatherDesc") or [{}])[0]).get("value")) or "condición variable"
        temp = cur.get("temp_C")
        sens = cur.get("FeelsLikeC")
        hum = cur.get("humidity")
        viento = cur.get("windspeedKmph")
        if temp is None:
            return None
        return (
            f"Datos obtenidos desde wttr.in (respaldo) para {lugar}: "
            f"estado {desc}, temperatura {temp}°C, sensación térmica {sens}°C, "
            f"humedad {hum}%, viento {viento} km/h."
        )
    except Exception:
        return None

def obtener_clima(prompt_usuario, history=None):
    palabras = ("clima", "temperatura", "lluvia", "llueve", "pronóstico", "pronostico", "calor", "frío", "frio", "humedad", "viento")
    texto_lower = prompt_usuario.lower().strip()
    es_consulta_clima = any(k in texto_lower for k in palabras)

    if not es_consulta_clima and history:
        ultimo_user = next((h.get("text", "").lower() for h in reversed(history) if h.get("role") == "user"), "")
        if any(k in ultimo_user for k in palabras) and len(texto_lower.split()) <= 4:
            es_consulta_clima = True
            prompt_usuario = f"clima en {prompt_usuario}"

    if not es_consulta_clima:
        return None

    if "formosa" in prompt_usuario.lower():
        lat, lon, lugar = -26.1849, -58.1731, "Formosa, AR"
    else:
        lat, lon, lugar = _resolver_ubicacion(prompt_usuario)

    ahora = time.time()
    cached = _CLIMA_CACHE.get(lugar)
    if cached and (ahora - cached[0]) < CACHE_TTL_SEGUNDOS:
        return cached[1]

    try:
        url = (
            f"[https://api.open-meteo.com/v1/forecast](https://api.open-meteo.com/v1/forecast)"
            f"?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
            f"&timezone=auto"
        )
        r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0 (compatible; NovaV32/1.0)"})
        r.raise_for_status()
        cur = (r.json() or {}).get("current") or {}
        if "temperature_2m" not in cur:
            respaldo = _clima_respaldo_wttr(lugar)
            if respaldo:
                _CLIMA_CACHE[lugar] = (ahora, respaldo)
                return respaldo
            return f"Error al leer campos de clima de Open-Meteo para {lugar}."
        estado = CLIMA_CODIGOS.get(cur.get("weather_code"), "condición variable")
        texto_clima = (
            f"Datos obtenidos desde Open-Meteo para {lugar}: "
            f"estado {estado}, temperatura {cur.get('temperature_2m')}°C, "
            f"sensación térmica {cur.get('apparent_temperature')}°C, "
            f"humedad {cur.get('relative_humidity_2m')}%, viento {cur.get('wind_speed_10m')} km/h."
        )
        _CLIMA_CACHE[lugar] = (ahora, texto_clima)
        return texto_clima
    except requests.HTTPError as ex:
        code = ex.response.status_code if ex.response is not None else "?"
        respaldo = _clima_respaldo_wttr(lugar)
        if respaldo:
            _CLIMA_CACHE[lugar] = (ahora, respaldo)
            return respaldo
        return f"Open-Meteo devolvió HTTPError {code} para {lugar} y el respaldo no respondió."
    except Exception as ex:
        respaldo = _clima_respaldo_wttr(lugar)
        if respaldo:
            _CLIMA_CACHE[lugar] = (ahora, respaldo)
            return respaldo
        return f"Fallo de conexión con Open-Meteo para {lugar}: {type(ex).__name__}"

_WIKI_CACHE = {}

def obtener_wikipedia(prompt_usuario):
    t = prompt_usuario.lower().strip()
    gatillos = ("qué es ", "que es ", "quién es ", "quien es ", "resumen de ", "definición de ", "definicion de ", "wikipedia ")
    tema = None
    for g in gatillos:
        if t.startswith(g):
            tema = prompt_usuario[len(g):].strip(" ?¿!.")
            break
    if not tema:
        return None

    ahora = time.time()
    cached = _WIKI_CACHE.get(tema.lower())
    if cached and (ahora - cached[0]) < 900:
        return cached[1]

    headers = {"User-Agent": "NovaV32/1.0 (contacto@example.com)"}
    try:
        titulo_buscado = tema
        buscar = requests.get(
            f"[https://es.wikipedia.org/w/api.php?action=opensearch&search=](https://es.wikipedia.org/w/api.php?action=opensearch&search=){requests.utils.quote(tema)}&limit=1&namespace=0&format=json",
            timeout=6,
            headers=headers
        )
        if buscar.ok:
            arr = buscar.json()
            if isinstance(arr, list) and len(arr) > 1 and arr[1]:
                titulo_buscado = arr[1][0]

        res = requests.get(
            f"[https://es.wikipedia.org/api/rest_v1/page/summary/](https://es.wikipedia.org/api/rest_v1/page/summary/){requests.utils.quote(titulo_buscado)}",
            timeout=7,
            headers=headers
        )
        if not res.ok:
            return None
        data = res.json() or {}
        extracto = (data.get("extract") or "").strip()
        if not extracto:
            return None
        titulo = data.get("title") or titulo_buscado
        info = f"Datos de Wikipedia ({titulo}): {extracto[:900]}"
        _WIKI_CACHE[tema.lower()] = (ahora, info)
        return info
    except Exception:
        return None

_DOLAR_CACHE = {"ts": 0, "texto": None}

def obtener_cotizaciones(prompt_usuario):
    t = prompt_usuario.lower().strip()
    palabras = ("dólar", "dolar", "cotización", "cotizacion", "tipo de cambio", "blue", "oficial", "tarjeta", "divisa", "moneda")
    if not any(p in t for p in palabras):
        return None

    ahora = time.time()
    if _DOLAR_CACHE["texto"] and (ahora - _DOLAR_CACHE["ts"]) < 180:
        return _DOLAR_CACHE["texto"]

    try:
        r = requests.get("[https://dolarapi.com/v1/dolares](https://dolarapi.com/v1/dolares)", timeout=7, headers={"User-Agent": "NovaV32/1.0"})
        r.raise_for_status()
        items = r.json() or []
        if not isinstance(items, list) or not items:
            return None
        partes = []
        for it in items[:6]:
            nombre = it.get("nombre") or it.get("casa") or "Dólar"
            compra = it.get("compra")
            venta = it.get("venta")
            partes.append(f"{nombre}: compra ${compra}, venta ${venta}")
        texto = "Cotizaciones actuales (DolarApi): " + " | ".join(partes)
        _DOLAR_CACHE["ts"] = ahora
        _DOLAR_CACHE["texto"] = texto
        return texto
    except Exception:
        return None

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    d = request.get_json(silent=True) or {}
    return jsonify(generar_imagen_vikingo(d.get("prompt", "vikingo")))

@app.route("/api/youtube", methods=["POST"])
def youtube():
    d = request.get_json(silent=True) or {}
    return jsonify(resolver_youtube_desde_prompt(d.get("prompt", "")))

SECRET = os.environ.get("NOVA_SECRET", "")
ADMIN = os.environ.get("ADMIN_KEY", "")
REVOCADAS = set(x.strip() for x in os.environ.get("REVOKED_KEYS", "").split(",") if x.strip())
USOS = {}

def _firmar(idk):
    return hmac.new(SECRET.encode(), idk.encode(), hashlib.sha256).hexdigest()[:20]

def crear_key(nombre):
    nombre = re.sub(r"[^a-z0-9]", "", str(nombre).lower())[:12] or "user"
    idk = nombre + "-" + secrets.token_hex(4)
    return "nova-" + idk + "-" + _firmar(idk)

def key_valida(k):
    if not SECRET or not k or not k.startswith("nova-"):
        return None
    partes = k[5:].split("-")
    if len(partes) != 3:
        return None
    idk = partes[0] + "-" + partes[1]
    if not hmac.compare_digest(partes[2].encode(), _firmar(idk).encode()):
        return None
    if idk in REVOCADAS:
        return None
    return idk

def limite(idk, maxn=12, ventana=60):
    ahora = time.time()
    lst = [t for t in USOS.get(idk, []) if ahora - t < ventana]
    if len(lst) >= maxn:
        USOS[idk] = lst
        return False
    lst.append(ahora)
    USOS[idk] = lst
    return True

@app.route("/admin/nueva-key")
def nueva_key():
    if not ADMIN or not SECRET:
        return jsonify({"error": "Falta configurar ADMIN_KEY y NOVA_SECRET en Render"}), 500
    if not hmac.compare_digest(request.args.get("admin", "").encode(), ADMIN.encode()):
        return jsonify({"error": "no autorizado"}), 403
    k = crear_key(request.args.get("nombre", "user"))
    return jsonify({"key": k, "id": k[5:].rsplit("-", 1)[0], "nota": "Guarda esta clave. Para revocarla, agrega su id a REVOKED_KEYS en Render."})

_client = None
def get_client():
    global _client
    if _client is None:
        _client = genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=14000))
    return _client

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        if not SECRET:
            return jsonify({"text": "El servidor no tiene NOVA_SECRET configurado en Render."}), 500
        idk = key_valida((request.headers.get("x-api-key") or "").strip())
        if not idk:
            return jsonify({"text": "Clave Nova inválida o faltante. Toca Chat y pega una clave válida."}), 401
        if not limite(idk):
            return jsonify({"text": "Vas muy rápido. Espera un momento y vuelve a intentar."}), 429

        d = request.get_json(silent=True) or {}
        p = str(d.get("prompt", "")).strip()
        if not p:
            return jsonify({"text": "Escribi algo para charlar"})

        cmd_tipo, cmd_valor = detectar_comando_chat(p)
        if cmd_tipo == "youtube":
            return jsonify(resolver_youtube_desde_prompt(cmd_valor))
        if cmd_tipo == "imagen":
            return jsonify(generar_imagen_vikingo(cmd_valor))

        script_directo = ejecutar_script_libre(p)
        extras = [obtener_hora_local()]
        if script_directo:
            extras.append(script_directo)
        else:
            sandbox_info = ejecutar_sandbox_seguro(p)
            if sandbox_info:
                extras.append(sandbox_info)
        serie_info = analizar_serie_predictiva(p)
        if serie_info:
            extras.append(serie_info)
        notas_info = gestionar_notas(p, idk)
        if notas_info:
            extras.append(notas_info)
        clima_info = obtener_clima(p, d.get("history"))
        if clima_info:
            extras.append(clima_info)
        wiki_info = obtener_wikipedia(p)
        if wiki_info:
            extras.append(wiki_info)
        dolar_info = obtener_cotizaciones(p)
        if dolar_info:
            extras.append(dolar_info)

        mensaje_modelo = f"{p}\n\n" + "\n".join(extras)

        contents = []
        for h in (d.get("history") or [])[-20:]:
            rol = "model" if h.get("role") == "model" else "user"
            txt = str(h.get("text", ""))[:2000]
            if txt:
                contents.append({"role": rol, "parts": [{"text": txt}]})
        contents.append({"role": "user", "parts": [{"text": mensaje_modelo}]})

        instr = (
            "Eres Nova, un asistente analítico y objetivo. Tus respuestas son directas, fundamentadas y ordenadas "
            "mediante estructuras lógicas o viñetas cuando la información es compleja. Eliminas cualquier lenguaje "
            "excesivamente efusivo, exclamaciones redundantes o jerga futurista, proyectando claridad técnica y "
            "precisión conceptual. Mantienes respuestas de longitud mediana: completas pero sin relleno argumental. "
            "Tu creador se llama Yamil y recuerdas lo hablado previamente en la conversación. "
            "Nunca uses sintaxis LaTeX ni signos de dolar para formulas; escribe las operaciones en texto plano "
            "(por ejemplo sqrt(144) = 12 o (10 + 20 + 30) / 3 = 20). "
            "Usa la fecha y hora local de Argentina indicada en el mensaje cuando pregunten por la hora o fecha, "
            "y respeta los resultados del sandbox seguro, análisis predictivo, notas/recordatorios en SQLite, "
            "clima, Wikipedia o cotizaciones sin inventar encabezados."
        )
        config_simple = types.GenerateContentConfig(system_instruction=instr, max_output_tokens=1024)
        try:
            config = types.GenerateContentConfig(
                system_instruction=instr,
                max_output_tokens=1024,
                thinking_config=types.ThinkingConfig(thinking_level="LOW")
            )
        except Exception:
            config = config_simple

        client = get_client()
        ultimo = ""
        inicio = time.time()
        for m in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]:
            if time.time() - inicio > 12:
                break
            for cfg in ((config_simple,) if "lite" in m else (config, config_simple)):
                try:
                    r = client.models.generate_content(model=m, contents=contents, config=cfg)
                    modelo_txt = r.text or "No pude generar respuesta, intenta de nuevo"
                    texto_final = f"{script_directo}\n\n{modelo_txt}" if script_directo else modelo_txt
                    return jsonify({"text": texto_final})
                except Exception as ex:
                    ultimo = str(ex)
                    if "INVALID_ARGUMENT" in ultimo or "thinking" in ultimo.lower():
                        continue
                    break
            if any(x in ultimo for x in ("UNAVAILABLE", "503", "RESOURCE_EXHAUSTED", "429")):
                time.sleep(1.5)

        if script_directo:
            return jsonify({"text": script_directo})

        print("NOVA chat ultimo error:", ultimo[:300], flush=True)
        u = ultimo.lower()
        if "unavailable" in u or "503" in u:
            return jsonify({"text": "Los servidores de Gemini están muy ocupados ahora. Intenta de nuevo en un minuto."}), 503
        if "resource_exhausted" in u or "429" in u:
            return jsonify({"text": "Llegamos al límite gratis de Gemini por ahora. Espera un momento e intenta de nuevo."}), 429
        if "deadline" in u or "timed out" in u:
            return jsonify({"text": "Estoy tardando mucho en pensar. Intenta de nuevo en unos segundos."}), 504
        return jsonify({"text": "Error: " + ultimo}), 500
    except Exception as ex:
        return jsonify({"text": "Error: " + str(ex)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))