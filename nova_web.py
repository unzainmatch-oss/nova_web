import os, base64, random, re, secrets, hmac, hashlib, time, sqlite3, statistics, math, ast
import subprocess, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify
import requests
from google import genai
from google.genai import types

app = Flask(__name__)
ZONA_AR = ZoneInfo("America/Argentina/Buenos_Aires")
DB_PATH = os.environ.get("NOVA_DB_PATH", "nova_notas.db")
UA = {"User-Agent": "Mozilla/5.0 (compatible; NovaV32/1.0)"}


def db(sql, params=(), modo=None):
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        if modo == "all":
            return cur.fetchall()
        if modo == "id":
            return cur.lastrowid
        return cur.rowcount
    finally:
        conn.close()


db("CREATE TABLE IF NOT EXISTS notas (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT NOT NULL, contenido TEXT NOT NULL, creado_en TEXT NOT NULL)")


def obtener_hora_local():
    ahora = datetime.now(ZONA_AR)
    return f"Fecha y hora actual (America/Argentina/Buenos_Aires): {ahora.strftime('%d/%m/%Y %H:%M:%S')}."


def gestionar_notas(prompt_usuario, uid):
    t = prompt_usuario.strip()
    tl = t.lower()
    for pat in (
        r"^(?:anota|anotá|guarda|guardá|recuérdame|recuerdame|recordame|recordá|crea una nota|agrega una nota)\s+(?:que\s+)?(.+)$",
        r"^(?:nota|recordatorio)\s*:\s*(.+)$",
    ):
        m = re.match(pat, t, flags=re.IGNORECASE)
        if m and m.group(1).strip():
            texto = m.group(1).strip()
            ahora = datetime.now(ZONA_AR).strftime("%d/%m/%Y %H:%M")
            nid = db("INSERT INTO notas (usuario_id, contenido, creado_en) VALUES (?, ?, ?)", (uid, texto, ahora), "id")
            return f"Nota guardada con ID #{nid}: '{texto}' ({ahora})."
    m = re.match(r"^(?:borra|borrá|elimina|eliminá|quita|quitá)\s+(?:la\s+)?nota\s+#?(\d+)$", tl)
    if m:
        nid = int(m.group(1))
        n = db("DELETE FROM notas WHERE id = ? AND usuario_id = ?", (nid, uid))
        return f"Nota #{nid} eliminada." if n else f"No se encontró la nota #{nid} para tu clave."
    if any(k in tl for k in ("borra mis notas", "borrá mis notas", "elimina mis notas", "eliminá mis notas", "limpia mis notas")):
        db("DELETE FROM notas WHERE usuario_id = ?", (uid,))
        return "Todas tus notas y recordatorios guardados fueron eliminados."
    # Solo frases cortas, para no disparar la lectura de notas dentro de cualquier texto largo.
    if len(tl.split()) <= 6 and any(k in tl for k in ("mis notas", "mis recordatorios", "qué notas tengo", "que notas tengo", "lee mis notas", "ver notas", "ver recordatorios")):
        filas = db("SELECT id, contenido, creado_en FROM notas WHERE usuario_id = ? ORDER BY id DESC LIMIT 20", (uid,), "all")
        if not filas:
            return "No tienes notas ni recordatorios guardados."
        return "Notas guardadas:\n" + "\n".join(f"#{r[0]} ({r[2]}): {r[1]}" for r in filas)
    return None


def analizar_serie_predictiva(prompt_usuario):
    tl = prompt_usuario.lower()
    gatillos = ("predice", "predecir", "proyecta", "proyectar", "tendencia", "pronostica", "pronosticar",
                "regresión", "regresion", "media móvil", "media movil", "serie de", "analiza la serie",
                "analiza los datos", "analiza estos")
    if not any(g in tl for g in gatillos):
        return None
    valores = []
    for tok in re.findall(r"(?<![a-zA-Z0-9_])-?\d+(?:[.,]\d+)?", prompt_usuario):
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
    desvio = statistics.stdev(valores)
    xs = list(range(n))
    x_mean = statistics.mean(xs)
    denom = sum((x - x_mean) ** 2 for x in xs)
    pendiente = sum((x - x_mean) * (y - promedio) for x, y in zip(xs, valores)) / denom if denom else 0.0
    intercepto = promedio - pendiente * x_mean
    proyeccion = [round(intercepto + pendiente * (n + k), 4) for k in range(3)]
    ses = valores[0]
    for v in valores[1:]:
        ses = 0.4 * v + 0.6 * ses
    ventana = min(3, n)
    direccion = "creciente (al alza)" if pendiente > 1e-6 else "decreciente (a la baja)" if pendiente < -1e-6 else "estable / plana"
    return (
        f"Análisis predictivo nativo (n={n} puntos): valores={valores} | "
        f"promedio={round(promedio, 4)}, mediana={round(statistics.median(valores), 4)}, "
        f"mínimo={min(valores)}, máximo={max(valores)}, desv_estándar={round(desvio, 4)} | "
        f"tendencia={direccion}, pendiente_por_paso={round(pendiente, 4)}, "
        f"media_móvil_{ventana}={round(statistics.mean(valores[-ventana:]), 4)}, "
        f"suavizamiento_exponencial_siguiente={round(ses, 4)}, proyección_lineal_3_pasos={proyeccion}."
    )


_SANDBOX_NAMES = {
    "pi": math.pi, "e": math.e, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "log": math.log, "log10": math.log10, "exp": math.exp, "fabs": math.fabs, "ceil": math.ceil,
    "floor": math.floor, "mean": statistics.mean, "median": statistics.median, "stdev": statistics.stdev,
    "pstdev": statistics.pstdev, "variance": statistics.variance, "min": min, "max": max, "abs": abs, "round": round,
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
_UNARYOPS = {ast.UAdd: lambda a: +a, ast.USub: lambda a: -a}


def _eval_ast_node(node, pasos):
    if pasos[0] <= 0:
        raise ValueError("Límite de pasos alcanzado")
    pasos[0] -= 1
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, pasos)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in _SANDBOX_NAMES:
            return _SANDBOX_NAMES[node.id]
        raise ValueError(f"Símbolo no permitido: {node.id}")
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARYOPS:
        return _UNARYOPS[type(node.op)](_eval_ast_node(node.operand, pasos))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        izq = _eval_ast_node(node.left, pasos)
        der = _eval_ast_node(node.right, pasos)
        if isinstance(izq, (list, tuple)) or isinstance(der, (list, tuple)):
            if not isinstance(node.op, ast.Add):
                raise ValueError("Operación no permitida con listas")
        if isinstance(node.op, ast.Pow):
            if isinstance(der, (int, float)) and abs(der) > 1000:
                raise ValueError("Exponente fuera de rango seguro")
            if isinstance(izq, int) and isinstance(der, int) and der > 0 and izq.bit_length() * der > 20000:
                raise ValueError("Resultado demasiado grande")
        return _BINOPS[type(node.op)](izq, der)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _SANDBOX_NAMES.get(node.func.id)
        if not callable(fn):
            raise ValueError(f"Función no permitida: {node.func.id}")
        return fn(*[_eval_ast_node(a, pasos) for a in node.args])
    if isinstance(node, (ast.List, ast.Tuple)):
        if len(node.elts) > 5000:
            raise ValueError("Lista demasiado larga")
        elementos = [_eval_ast_node(e, pasos) for e in node.elts]
        return elementos if isinstance(node, ast.List) else tuple(elementos)
    raise ValueError("Construcción no permitida")


def _simular_monte_carlo_seguro(prompt_usuario):
    tl = prompt_usuario.lower()
    if not any(k in tl for k in ("simula", "simular", "simulacion", "simulación", "monte carlo")):
        return None
    m_n = re.search(r"(\d{2,6})\s*(?:veces|iteraciones|simulaciones|muestras|intentos|lanzamientos|casos)", tl)
    n_iter = max(10, min(int(m_n.group(1)) if m_n else 10000, 50000))
    rng = random.Random()  # semilla variable: cada simulación da muestras distintas
    inicio = time.time()
    es_caminata = any(w in tl for w in ("caminata", "pasos", "trayectoria", "camino"))
    pasos = 30
    m_pasos = re.search(r"(\d{1,4})\s*pasos", tl)
    if m_pasos:
        pasos = max(2, min(int(m_pasos.group(1)), 500))
    resultados = []
    for _ in range(n_iter):
        if time.time() - inicio > 1.5:
            break
        resultados.append(sum(rng.choice((-1.0, 1.0)) for _ in range(pasos)) if es_caminata else rng.gauss(100.0, 15.0))
    if not resultados:
        return None
    desvio = statistics.stdev(resultados) if len(resultados) > 1 else 0.0
    modo = f"caminata_{pasos}_pasos" if es_caminata else "normal_100_15"
    return (
        f"Simulación (n={len(resultados)} muestras, modo={modo}): media={round(statistics.mean(resultados), 4)}, "
        f"desv_estándar={round(desvio, 4)}, mínimo={round(min(resultados), 4)}, máximo={round(max(resultados), 4)}."
    )


def ejecutar_sandbox_seguro(prompt_usuario):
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
        val = _eval_ast_node(ast.parse(expr, mode="eval"), [2500])
        if isinstance(val, float) and not math.isfinite(val):
            return "Cálculo: resultado no finito (división por cero o desborde)."
        return f"Cálculo exacto: expresión='{expr}' -> resultado={round(val, 6) if isinstance(val, float) else val}."
    except Exception as ex:
        return f"Cálculo: no se pudo evaluar '{expr}' de forma segura ({type(ex).__name__})."


# Módulos y llamadas que el código generado NO puede usar. Es una barrera de fricción,
# no un aislamiento real: para eso hace falta un contenedor sin red (ver nota al final).
_IMPORTS_PROHIBIDOS = {
    "os", "sys", "subprocess", "socket", "shutil", "ctypes", "requests", "urllib", "http", "ftplib",
    "smtplib", "telnetlib", "multiprocessing", "threading", "signal", "pathlib", "importlib", "builtins",
    "pickle", "marshal", "sqlite3", "asyncio", "select", "selectors", "pty", "resource", "gc", "inspect",
}
_LLAMADAS_PROHIBIDAS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint", "getattr", "setattr", "globals", "locals", "vars"}


def analizar_estatico_python(codigo):
    try:
        arbol = ast.parse(codigo)
    except SyntaxError as ex:
        return {"ok": False, "detalle": f"SyntaxError en línea {ex.lineno}: {ex.msg}"}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            for a in nodo.names:
                if a.name.split(".")[0] in _IMPORTS_PROHIBIDOS:
                    return {"ok": False, "detalle": f"Import no permitido en el sandbox: {a.name}"}
        elif isinstance(nodo, ast.ImportFrom):
            if (nodo.module or "").split(".")[0] in _IMPORTS_PROHIBIDOS:
                return {"ok": False, "detalle": f"Import no permitido en el sandbox: {nodo.module}"}
        elif isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in _LLAMADAS_PROHIBIDAS:
            if nodo.func.id == "open" and nodo.args and isinstance(nodo.args[0], ast.Constant) \
                    and isinstance(nodo.args[0].value, str) and nodo.args[0].value.startswith("adjunto"):
                continue  # abrir el adjunto local sí está permitido
            return {"ok": False, "detalle": f"Llamada no permitida en el sandbox: {nodo.func.id}()"}
        elif isinstance(nodo, ast.Attribute) and nodo.attr.startswith("__"):
            return {"ok": False, "detalle": f"Atributo no permitido en el sandbox: {nodo.attr}"}
    return {"ok": True, "detalle": "Sintaxis válida y sin construcciones prohibidas."}


def _limites_proceso():
    """Se ejecuta en el hijo antes de lanzar Python (solo Linux/macOS)."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (5 * 1024 * 1024, 5 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.setsid()
    except Exception:
        pass


def _decodificar_adjunto_data_url(data_url, max_bytes=2_000_000):
    if not data_url or not isinstance(data_url, str) or not data_url.startswith("data:"):
        return None, None
    try:
        cabecera, b64 = data_url.split(",", 1)
        mime = cabecera.split(";")[0].replace("data:", "").strip() or "application/octet-stream"
        raw = base64.b64decode(b64, validate=True)
        if not raw or len(raw) > max_bytes:
            return None, None
        return raw, mime
    except Exception:
        return None, None


def ejecutar_codigo_sandbox(codigo, timeout_seg=4, max_chars=2500, perfilar=True, adjunto_bytes=None, adjunto_mime=None):
    estatico = analizar_estatico_python(codigo)
    if not estatico["ok"]:
        return {
            "ok": False,
            "returncode": -2,
            "stdout": "",
            "stderr": estatico["detalle"],
            "metricas": "Análisis estático fallido antes de ejecutar.",
        }

    runner = (
        "import array, cProfile, io, math, os, pstats, runpy, struct, sys, time, tracemalloc, wave, zlib\n"
        "script_path = sys.argv[1]\n"
        "perfil = sys.argv[2] == '1'\n"
        "tracemalloc.start()\n"
        "pr = cProfile.Profile() if perfil else None\n"
        "t0 = time.perf_counter()\n"
        "if pr: pr.enable()\n"
        "try:\n"
        "    runpy.run_path(script_path, run_name='__main__')\n"
        "finally:\n"
        "    if pr: pr.disable()\n"
        "    dt_ms = (time.perf_counter() - t0) * 1000.0\n"
        "    _, peak_bytes = tracemalloc.get_traced_memory()\n"
        "    tracemalloc.stop()\n"
        "    print(f'__METRICAS__|tiempo_ms={dt_ms:.2f}|pico_memoria_kb={peak_bytes / 1024:.1f}')\n"
        "    if pr:\n"
        "        s = io.StringIO()\n"
        "        pstats.Stats(pr, stream=s).sort_stats('tottime').print_stats(5)\n"
        "        print('__PERFIL__|' + s.getvalue().replace('\\n', ' // ')[:900])\n"
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        ruta_script = os.path.join(tmpdir, "prueba.py")
        ruta_runner = os.path.join(tmpdir, "runner.py")
        if adjunto_bytes:
            ext = ".wav" if "wav" in (adjunto_mime or "") else ".bin"
            with open(os.path.join(tmpdir, "adjunto" + ext), "wb") as af:
                af.write(adjunto_bytes)
        with open(ruta_script, "w", encoding="utf-8") as f:
            f.write(codigo)
        with open(ruta_runner, "w", encoding="utf-8") as f:
            f.write(runner)

        env_limpio = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

        try:
            proc = subprocess.run(
                [sys.executable, "-I", ruta_runner, ruta_script, "1" if perfilar else "0"],
                cwd=tmpdir,
                env=env_limpio,
                capture_output=True,
                text=True,
                timeout=timeout_seg,
                preexec_fn=_limites_proceso if os.name == "posix" else None,
            )
            raw_out = proc.stdout or ""
            metricas_txt = ""
            perfil_txt = ""
            lineas_limpias = []
            for ln in raw_out.splitlines():
                if ln.startswith("__METRICAS__|"):
                    metricas_txt = ln.split("|", 1)[1]
                elif ln.startswith("__PERFIL__|"):
                    perfil_txt = ln.split("|", 1)[1]
                else:
                    lineas_limpias.append(ln)

            resumen_metricas = metricas_txt or "Sin métricas registradas"
            if perfil_txt:
                resumen_metricas += f" | top_funciones: {perfil_txt}"

            return {
                "ok": proc.returncode == 0,
                "returncode": proc.returncode,
                "stdout": "\n".join(lineas_limpias)[:max_chars],
                "stderr": (proc.stderr or "")[:max_chars],
                "metricas": resumen_metricas[:1400],
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"Tiempo límite excedido ({timeout_seg}s).",
                "metricas": f"Timeout a los {timeout_seg}s.",
            }
        except Exception as ex:
            return {
                "ok": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"Error de ejecución: {type(ex).__name__}: {ex}",
                "metricas": "Error en runner.",
            }


def _extraer_bloque_python(texto):
    t = (texto or "").strip()
    m = re.search(r"```(?:python)?\s*\n([\s\S]*?)```", t, flags=re.IGNORECASE)
    if m:
        codigo = m.group(1)
    else:
        codigo = re.sub(r"^```(?:python)?\s*", "", t, flags=re.IGNORECASE)
        codigo = re.sub(r"```\s*$", "", codigo)
    lineas = [ln for ln in codigo.splitlines() if not re.match(r"^\s*```[a-zA-Z0-9_-]*\s*$", ln)]
    return "\n".join(lineas).strip()


def resolver_con_sandbox(client, prompt_usuario, max_intentos=3, adjunto_bytes=None, adjunto_mime=None):
    codigo_actual = ""
    ultimo_resultado = None
    nota_adjunto = ""
    if adjunto_bytes:
        nota_adjunto = f"\nNota: hay un archivo adjunto guardado en el directorio de trabajo ('adjunto.wav' o 'adjunto.bin', {len(adjunto_bytes)} bytes, tipo={adjunto_mime})."

    for intento in range(1, max_intentos + 1):
        if intento == 1:
            instruccion_paso = (
                "Escribe un script o función de Python autocontenida y ejecutable para resolver, depurar, medir o "
                "procesar/reescribir datos de audio (wave/array/struct) o estructuras binarias/3D/comprimidas (struct/zlib). "
                "No uses os, sys, subprocess, red ni open() salvo para el adjunto local. "
                "Verifica siempre la validez de la salida o cabecera generada e imprime resúmenes clave con print(). "
                "Devuelve únicamente código Python limpio sin fences markdown." + nota_adjunto
            )
            entrada = f"Pedido: {prompt_usuario}\n\n{instruccion_paso}"
        else:
            entrada = (
                f"Pedido original: {prompt_usuario}\n\n"
                f"Código anterior (intento {intento - 1}):\n```python\n{codigo_actual}\n```\n\n"
                f"Error / salida obtenida:\n{ultimo_resultado['stderr'] or ultimo_resultado['stdout']}\n\n"
                "Corrige el error y devuelve únicamente el código Python corregido sin fences markdown."
            )

        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=entrada,
            config=types.GenerateContentConfig(
                system_instruction="Eres un programador preciso. Escribe código Python limpio, seguro y verificable.",
                max_output_tokens=1024,
            ),
        )
        codigo_actual = _extraer_bloque_python(resp.text or "")
        if not codigo_actual:
            return "No se pudo generar código ejecutable para probar."

        ultimo_resultado = ejecutar_codigo_sandbox(
            codigo_actual, adjunto_bytes=adjunto_bytes, adjunto_mime=adjunto_mime
        )
        if ultimo_resultado["ok"]:
            resumen_prompt = (
                f"El usuario pidió: {prompt_usuario}\n\n"
                f"El código se ejecutó correctamente en el intento {intento}.\n"
                f"Código:\n```python\n{codigo_actual}\n```\n"
                f"Salida (stdout):\n{ultimo_resultado['stdout'] or '(sin salida por consola)'}\n"
                f"Métricas y perfilado:\n{ultimo_resultado['metricas']}\n\n"
                "Explica brevemente el resultado verificable, los cambios/validaciones en el recurso o formato binario, "
                "y el tiempo/memoria medidos, sin usar LaTeX ni signos de dólar para fórmulas."
            )
            final_resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=resumen_prompt,
                config=types.GenerateContentConfig(system_instruction=INSTRUCCION, max_output_tokens=1024),
            )
            return final_resp.text or ultimo_resultado["stdout"]

    return (
        f"Se agotaron los {max_intentos} intentos de prueba automática.\n"
        f"Último error:\n{ultimo_resultado['stderr']}\n\n"
        f"Último código probado:\n```python\n{codigo_actual}\n```"
    )


HTML = r"""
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
input[type=text]{flex:1;min-width:0;background:#1a212b;border:1px solid #2a3441;border-radius:12px;padding:10px;color:#e2e8f0}
input[type=text]:focus{outline:none;border-color:#3b82f6}
.time{font-size:11px;color:#94a3b8;text-align:right;margin-top:4px}
#reactorWrap{display:flex;justify-content:center;padding:6px 0;background:#0f1115}
#reactor{width:120px;height:120px}
.mic-on{background:#ef4444!important}
</style></head><body>
<div class="header"><b>NOVA V32</b><button style="background:#3b82f6;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0;cursor:pointer" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);localStorage.setItem('novamodo','chat');location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button></div>
<div id="reactorWrap"><canvas id="reactor" width="240" height="240"></canvas></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay"><div class="cine-top"><div class="bulb-btn" id="bulbBtn" onclick="prenderYSalir()">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div><div class="cine-info"><div class="cine-title" id="cineTitle">pete vs vengadores</div><div class="cine-btn cine-btn-blue">🎬 CINE</div><div class="cine-btn cine-btn-pink" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">⛶ LLENO</div><div class="cine-box"><div class="cine-box-tag">⚡ MODO CINE ACTIVO</div><div class="cine-box-sub" id="cineSub">Toca la bombilla arriba para volver al chat.</div></div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*,.wav,.obj,.stl,.bin" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none;cursor:pointer">📷</button><button id="micBtn" onclick="toggleEscucha()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none;cursor:pointer">🎤</button><button id="vozBtn" onclick="toggleVoz()" style="background:#1a212b;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:1px solid #2a3441;cursor:pointer">🔊</button><input id="txt" type="text" placeholder="Buscar..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 16px;border:none;cursor:pointer">></button></div>
<script>
let archivoBase64=null, modo=localStorage.getItem('novamodo')||'chat', historial=[];
try{ historial=JSON.parse(localStorage.getItem('hist')||'[]'); }catch(e){ historial=[]; }
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function limpiarTexto(t){
  return String(t||'')
    .replace(/\$\$([\s\S]*?)\$\$/g,'$1')
    .replace(/\$([^$\n]*\\[^$\n]*)\$/g,'$1')
    .replace(/\\frac\{([^{}]+)\}\{([^{}]+)\}/g,(m,a,b)=>{ const w=x=>/^[\w.]+$/.test(x.trim())?x.trim():'('+x.trim()+')'; return w(a)+' / '+w(b); })
    .replace(/\\sqrt\{([^{}]+)\}/g,'sqrt($1)')
    .replace(/\\text\{([^{}]+)\}/g,'$1')
    .replace(/\\times/g,'×').replace(/\\cdot/g,'·').replace(/\\(?:left|right)/g,'')
    .replace(/\*\*(.+?)\*\*/g,'$1')
    .replace(/^\s*\*\s+/gm,'• ');
}
function setTool(t){ modo=t; localStorage.setItem('novamodo',t); addMsg('Modo '+t,'bot',null,null,null,null,false); }
function reducirImagen(src,max){ return new Promise(res=>{ const im=new Image(); im.onload=()=>{ const k=Math.min(1,max/Math.max(im.width,im.height)); const c=document.createElement('canvas'); c.width=Math.round(im.width*k); c.height=Math.round(im.height*k); c.getContext('2d').drawImage(im,0,0,c.width,c.height); res(c.toDataURL('image/jpeg',0.85)); }; im.onerror=()=>res(src); im.src=src; }); }
function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=async e=>{ const esImg=(f.type||'').startsWith('image/'); archivoBase64=esImg?await reducirImagen(e.target.result,1280):e.target.result; addMsg(esImg?'Foto cargada':'Archivo cargado: '+f.name,'user',null,null,esImg?archivoBase64:null); }; r.readAsDataURL(f); i.value=''; }
function openCine(id,title){ document.getElementById('bulbBtn').classList.remove('encendido'); document.getElementById('cineTitle').innerText=title||'pete vs vengadores'; document.getElementById('cineSub').innerText='Reproduciendo: '+(title||'pete vs vengadores'); document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+encodeURIComponent(id)+'?autoplay=1&hl=es&modestbranding=1&rel=0" allowfullscreen></iframe>'; document.getElementById('cinemaOverlay').style.display='block'; document.body.style.overflow='hidden'; }
function prenderYSalir(){ document.getElementById('bulbBtn').classList.add('encendido'); setTimeout(closeCine, 220); }
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.body.style.overflow='auto'; }
function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true){
  ts=ts||Date.now();
  const textoLimpio=limpiarTexto(text);
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=textoLimpio; d.appendChild(p);
  if(videoId){
    const w=document.createElement('div'); w.className='video-wrap';
    const fr=document.createElement('iframe'); fr.src='https://www.youtube-nocookie.com/embed/'+encodeURIComponent(videoId)+'?hl=es&modestbranding=1&rel=0'; fr.allowFullscreen=true; w.appendChild(fr); d.appendChild(w);
    const a=document.createElement('div'); a.style.display='flex'; a.style.gap='8px'; a.style.marginTop='8px';
    const b1=document.createElement('button'); b1.className='mini-btn'; b1.innerText='🎬 CINE'; b1.addEventListener('click',()=>openCine(videoId,textoLimpio));
    const b2=document.createElement('button'); b2.className='mini-btn'; b2.innerText='⛶ LLENO'; b2.addEventListener('click',()=>w.requestFullscreen());
    a.appendChild(b1); a.appendChild(b2); d.appendChild(a);
  }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="https://img.youtube.com/vi/'+encodeURIComponent(v.id)+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>'; c.onclick=()=>openCine(v.id, v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im); }
  const hh=document.createElement('div'); hh.className='time'; hh.innerText=hora(ts); d.appendChild(hh);
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
  if(persistir){ mensajes.push({text:textoLimpio,who:who,videoId:videoId,videos:videos,hasImg:!!img,ts:ts}); guardar(); }
}
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return;
  let headers={'Content-Type':'application/json'};
  let k=(localStorage.getItem('novakey')||'').trim();
  if(!k){ k=(window.prompt('Pega tu clave Nova (empieza con nova-)')||'').trim(); if(!k){ addMsg('Necesitas una clave Nova para usar Nova.','bot'); return; } localStorage.setItem('novakey',k); }
  headers['x-api-key']=k;
  addMsg(t||'Generar','user',null,null,archivoBase64);
  document.getElementById('txt').value='';
  let e=modo==='vikingo'?'/api/generate':(modo==='chat'?'/api/chat':'/api/youtube');
  const th=document.createElement('div'); th.className='msg bot thinking'; th.innerHTML='Nova está pensando<span class="dots"></span>';
  document.getElementById('chat').appendChild(th); window.scrollTo(0,document.body.scrollHeight);
  setEstado('pensando');
  try{
    const r=await fetch(e,{method:'POST',headers:headers,body:JSON.stringify({prompt:t,image:archivoBase64,history:(modo==='chat'?historial:[])})});
    const data=await r.json();
    th.remove();
    if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null);
    setEstado('idle'); if(data.text) hablar(limpiarTexto(data.text));
    if(modo==='chat' && r.ok && data.text && !data.text.startsWith('Error')){
      historial.push({role:'user',text:t||'[foto]'},{role:'model',text:data.text});
      historial=historial.slice(-20);
      localStorage.setItem('hist',JSON.stringify(historial));
    }
  }catch(err){ setEstado('idle'); th.remove(); addMsg('El servidor está despertando o tardó mucho. Espera unos segundos y vuelve a intentar.','bot'); }
  archivoBase64=null;
}

let estadoNova='idle', colorNova='#3b82f6', vozOn=localStorage.getItem('novavoz')!=='0', reconocedor=null, escuchando=false;
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
function setEstado(e){ estadoNova=e; }

(function(){
  const c=document.getElementById('reactor'), g=c.getContext('2d'); let t=0;
  function dibujar(){
    t+=0.02;
    const w=c.width, cx=w/2, cy=w/2;
    const col={idle:colorNova,escuchando:'#22c55e',pensando:'#f59e0b',hablando:'#ef4444'}[estadoNova]||colorNova;
    const v={idle:0.5,escuchando:1.5,pensando:3,hablando:2}[estadoNova]||0.5;
    const pulso=1+0.06*Math.sin(t*v*3);
    g.clearRect(0,0,w,w);
    g.shadowColor=col; g.shadowBlur=18; g.strokeStyle=col; g.lineWidth=3;
    for(let i=0;i<3;i++){
      const r=(40+i*26)*pulso;
      const ang=t*v*(i%2?-1:1)+i;
      g.beginPath(); g.arc(cx,cy,r,ang,ang+Math.PI*1.3); g.stroke();
    }
    g.beginPath(); g.arc(cx,cy,18*pulso,0,Math.PI*2);
    g.fillStyle=col; g.globalAlpha=0.85; g.fill(); g.globalAlpha=1;
    requestAnimationFrame(dibujar);
  }
  dibujar();
})();

function hablar(texto){
  if(!vozOn||!window.speechSynthesis||!texto) return;
  speechSynthesis.cancel();
  const u=new SpeechSynthesisUtterance(String(texto).replace(/https?:\/\/\S+/g,'').slice(0,600));
  u.lang='es-AR';
  u.onstart=()=>setEstado('hablando');
  u.onend=()=>setEstado('idle');
  u.onerror=()=>setEstado('idle');
  speechSynthesis.speak(u);
}

function toggleVoz(){
  vozOn=!vozOn;
  localStorage.setItem('novavoz',vozOn?'1':'0');
  document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';
  if(!vozOn&&window.speechSynthesis) speechSynthesis.cancel();
}

function toggleEscucha(){
  if(!SR){ addMsg('Este navegador no soporta reconocimiento de voz. Usa Chrome.','bot',null,null,null,null,false); return; }
  if(escuchando){ reconocedor.stop(); return; }
  if(window.speechSynthesis) speechSynthesis.cancel();
  const mic=document.getElementById('micBtn');
  reconocedor=new SR();
  reconocedor.lang='es-AR';
  reconocedor.interimResults=false;
  reconocedor.onstart=()=>{ escuchando=true; setEstado('escuchando'); mic.classList.add('mic-on'); };
  reconocedor.onend=()=>{ escuchando=false; if(estadoNova==='escuchando') setEstado('idle'); mic.classList.remove('mic-on'); };
  reconocedor.onerror=()=>{ escuchando=false; setEstado('idle'); mic.classList.remove('mic-on'); };
  reconocedor.onresult=e=>{
    const txt=e.results[0][0].transcript;
    document.getElementById('txt').value=txt;
    enviar();
  };
  reconocedor.start();
}

document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';

window.onload=()=>{
  try{ localStorage.removeItem('chat'); }catch(e){}
  if(mensajes.length===0){ addMsg('Hola señor, como esta hoy','bot',null,null,null,null,false); }
  mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?'  📷 (imagen)':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false));
};
</script></body></html>
"""


def buscar_youtube(q):
    try:
        url = "https://www.youtube.com/results?search_query=" + requests.utils.quote(q)
        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        uniq = []
        for i in re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text):
            if i not in uniq:
                uniq.append(i)
            if len(uniq) >= 8:
                break
        return [{"id": i, "title": q} for i in uniq]
    except Exception:
        return []


def generar_imagen_vikingo(p):
    prompt_img = (p or "vikingo").strip() or "vikingo"
    try:
        url = ("https://image.pollinations.ai/prompt/" + requests.utils.quote(prompt_img + ", viking cinematic")
               + f"?width=768&height=1024&seed={random.randint(1, 9999999)}&model=flux&nologo=true")
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200 and len(r.content) > 5000:
            return {"text": f"Vikingo: {prompt_img}", "image": "data:image/jpeg;base64," + base64.b64encode(r.content).decode()}
    except Exception:
        pass
    return {"text": f"Vikingo: {prompt_img}", "image": None}


def resolver_youtube_desde_prompt(prompt):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m:
        return {"text": "Reproduciendo", "videoId": m.group(1)}
    if prompt.strip():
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
            "", tl).strip(" ?¿!.")
        limpio = limpio.replace(" en youtube", "").strip()
        if limpio:
            return ("youtube", limpio)
    if tl.startswith("vikingo") or any(k in tl for k in ("genera una imagen", "generá una imagen", "crea una imagen", "creá una imagen", "dibuja ", "dibujá ", "imagen de ")):
        limpio_img = re.sub(
            r"^(?:puedes\s+|podés\s+|por\s+favor\s+)*"
            r"(?:genera(?:r)?\s+(?:una\s+)?imagen(?:\s+(?:de|con|sobre))?|"
            r"crea(?:r)?\s+(?:una\s+)?imagen(?:\s+(?:de|con|sobre))?|"
            r"dibuja(?:r)?(?:\s+(?:un|una|a))?|"
            r"imagen\s+(?:de|con|sobre)|"
            r"vikingo(?:\s+(?:de|con|sobre))?)",
            "", tl).strip(" ?¿!.")
        return ("imagen", limpio_img or "vikingo")
    return (None, None)


CLIMA_CODIGOS = {0: "despejado", 1: "mayormente despejado", 2: "parcialmente nublado", 3: "nublado", 45: "niebla",
                 48: "niebla con escarcha", 51: "llovizna ligera", 53: "llovizna moderada", 55: "llovizna intensa",
                 61: "lluvia débil", 63: "lluvia moderada", 65: "lluvia fuerte", 80: "chubascos ligeros",
                 81: "chubascos moderados", 82: "chubascos fuertes", 95: "tormenta eléctrica"}
_CLIMA_CACHE = {}
CACHE_TTL_SEGUNDOS = 600


def _resolver_ubicacion(texto):
    m = re.search(r"\b(?:en|de|para)\s+([a-záéíóúñü\s]{2,30})$", texto.lower().strip())
    if m:
        candidato = re.sub(r"[?.!,]+$", "", m.group(1)).strip()
        if candidato and candidato not in ("el clima", "clima", "hoy", "ahora", "mi ciudad", "aca", "acá", "aquí", "aqui"):
            try:
                g = requests.get("https://geocoding-api.open-meteo.com/v1/search?name=" + requests.utils.quote(candidato) + "&count=1&language=es", timeout=6, headers=UA)
                resultados = (g.json() or {}).get("results") or []
                if resultados:
                    item = resultados[0]
                    nombre = item.get("name", candidato)
                    pais = item.get("country_code", "")
                    return float(item["latitude"]), float(item["longitude"]), f"{nombre}, {pais}" if pais else nombre
            except Exception:
                pass
    return -26.1849, -58.1731, "Formosa, AR"


def _clima_respaldo_wttr(lugar):
    try:
        r = requests.get("https://wttr.in/" + requests.utils.quote(lugar.split(",")[0].strip()) + "?format=j1", timeout=8, headers=UA)
        r.raise_for_status()
        cur = ((r.json() or {}).get("current_condition") or [{}])[0]
        desc = (((cur.get("lang_es") or cur.get("weatherDesc") or [{}])[0]).get("value")) or "condición variable"
        if cur.get("temp_C") is None:
            return None
        return (f"Datos obtenidos desde wttr.in (respaldo) para {lugar}: estado {desc}, temperatura {cur.get('temp_C')}°C, "
                f"sensación térmica {cur.get('FeelsLikeC')}°C, humedad {cur.get('humidity')}%, viento {cur.get('windspeedKmph')} km/h.")
    except Exception:
        return None


def obtener_clima(prompt_usuario, history=None):
    palabras = ("clima", "temperatura", "lluvia", "llueve", "pronóstico", "pronostico", "calor", "frío", "frio", "humedad", "viento")
    texto_lower = prompt_usuario.lower().strip()
    es_clima = any(k in texto_lower for k in palabras)
    if not es_clima and history:
        ultimo_user = next((h.get("text", "").lower() for h in reversed(history) if h.get("role") == "user"), "")
        if any(k in ultimo_user for k in palabras) and len(texto_lower.split()) <= 4:
            es_clima = True
            prompt_usuario = f"clima en {prompt_usuario}"
    if not es_clima:
        return None
    if "formosa" in prompt_usuario.lower():
        lat, lon, lugar = -26.1849, -58.1731, "Formosa, AR"
    else:
        lat, lon, lugar = _resolver_ubicacion(prompt_usuario)
    ahora = time.time()
    cached = _CLIMA_CACHE.get(lugar)
    if cached and ahora - cached[0] < CACHE_TTL_SEGUNDOS:
        return cached[1]
    texto = None
    try:
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s" % (lat, lon)
               + "&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m&timezone=auto")
        r = requests.get(url, timeout=8, headers=UA)
        r.raise_for_status()
        cur = (r.json() or {}).get("current") or {}
        if "temperature_2m" in cur:
            estado = CLIMA_CODIGOS.get(cur.get("weather_code"), "condición variable")
            texto = (f"Datos obtenidos desde Open-Meteo para {lugar}: estado {estado}, temperatura {cur.get('temperature_2m')}°C, "
                     f"sensación térmica {cur.get('apparent_temperature')}°C, humedad {cur.get('relative_humidity_2m')}%, "
                     f"viento {cur.get('wind_speed_10m')} km/h.")
    except Exception:
        pass
    texto = texto or _clima_respaldo_wttr(lugar)
    if texto:
        _CLIMA_CACHE[lugar] = (ahora, texto)
        return texto
    return f"No se pudo obtener el clima de {lugar} (Open-Meteo y el respaldo no respondieron)."


_WIKI_CACHE = {}


def obtener_wikipedia(prompt_usuario):
    t = prompt_usuario.lower().strip()
    tema = None
    for g in ("qué es ", "que es ", "quién es ", "quien es ", "resumen de ", "definición de ", "definicion de ", "wikipedia "):
        if t.startswith(g):
            tema = prompt_usuario[len(g):].strip(" ?¿!.")
            break
    if not tema:
        return None
    ahora = time.time()
    cached = _WIKI_CACHE.get(tema.lower())
    if cached and ahora - cached[0] < 900:
        return cached[1]
    headers = {"User-Agent": "NovaV32/1.0 (proyecto personal)"}
    try:
        titulo_buscado = tema
        buscar = requests.get("https://es.wikipedia.org/w/api.php?action=opensearch&search=" + requests.utils.quote(tema) + "&limit=1&namespace=0&format=json", timeout=6, headers=headers)
        if buscar.ok:
            arr = buscar.json()
            if isinstance(arr, list) and len(arr) > 1 and arr[1]:
                titulo_buscado = arr[1][0]
        res = requests.get("https://es.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(titulo_buscado), timeout=7, headers=headers)
        if not res.ok:
            return None
        data = res.json() or {}
        extracto = (data.get("extract") or "").strip()
        if not extracto:
            return None
        info = f"Datos de Wikipedia ({data.get('title') or titulo_buscado}): {extracto[:900]}"
        _WIKI_CACHE[tema.lower()] = (ahora, info)
        return info
    except Exception:
        return None


_NOTICIAS_CACHE = {}


def obtener_noticias(prompt_usuario):
    """Titulares recientes desde el RSS público de Google Noticias (gratis, sin clave)."""
    tl = prompt_usuario.lower().strip(" ?¿!.")
    if "noticia" not in tl and "novedades de" not in tl:
        return None
    m = re.search(r"(?:noticias|novedades)\s+(?:de|del|sobre|en|acerca de)\s+(.+)$", tl)
    tema = (m.group(1).strip() if m else "") or "Formosa Argentina"
    tema = tema[:80]
    ahora = time.time()
    cached = _NOTICIAS_CACHE.get(tema)
    if cached and ahora - cached[0] < 300:
        return cached[1]
    try:
        import xml.etree.ElementTree as ET
        url = ("https://news.google.com/rss/search?q=" + requests.utils.quote(tema)
               + "&hl=es-419&gl=AR&ceid=AR:es-419")
        r = requests.get(url, timeout=8, headers=UA)
        r.raise_for_status()
        raiz = ET.fromstring(r.content[:400000])
        lineas = []
        for it in raiz.iter("item"):
            titulo = (it.findtext("title") or "").strip()
            fuente = (it.findtext("source") or "").strip()
            fecha = (it.findtext("pubDate") or "").strip()[:16]
            if titulo:
                lineas.append(f"- {titulo}" + (f" ({fuente}, {fecha})" if fuente else f" ({fecha})"))
            if len(lineas) >= 6:
                break
        if not lineas:
            return f"No se encontraron titulares recientes sobre '{tema}' en Google Noticias."
        texto = f"Titulares recientes sobre '{tema}' (Google Noticias):\n" + "\n".join(lineas)
        _NOTICIAS_CACHE[tema] = (ahora, texto)
        return texto
    except Exception:
        return f"No se pudieron obtener noticias de '{tema}' en este momento (Google Noticias no respondió)."


_DOLAR_CACHE = {"ts": 0, "texto": None}


def obtener_cotizaciones(prompt_usuario):
    t = prompt_usuario.lower().strip()
    # Palabras más específicas: antes "tarjeta", "moneda" u "oficial" disparaban la consulta en cualquier contexto.
    if not any(p in t for p in ("dólar", "dolar", "cotización", "cotizacion", "tipo de cambio", "divisa")):
        return None
    ahora = time.time()
    if _DOLAR_CACHE["texto"] and ahora - _DOLAR_CACHE["ts"] < 180:
        return _DOLAR_CACHE["texto"]
    try:
        r = requests.get("https://dolarapi.com/v1/dolares", timeout=7, headers={"User-Agent": "NovaV32/1.0"})
        r.raise_for_status()
        items = r.json() or []
        if not isinstance(items, list) or not items:
            return None
        partes = [f"{it.get('nombre') or it.get('casa') or 'Dólar'}: compra ${it.get('compra')}, venta ${it.get('venta')}" for it in items[:6]]
        texto = "Cotizaciones actuales (DolarApi): " + " | ".join(partes)
        _DOLAR_CACHE.update(ts=ahora, texto=texto)
        return texto
    except Exception:
        return None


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


def _exigir_clave():
    """Valida clave y límite de uso. Devuelve (idk, None) o (None, respuesta_de_error)."""
    if not SECRET:
        return None, (jsonify({"text": "El servidor no tiene NOVA_SECRET configurado en Render."}), 500)
    idk = key_valida((request.headers.get("x-api-key") or "").strip())
    if not idk:
        return None, (jsonify({"text": "Clave Nova inválida o faltante. Toca Chat y pega una clave válida."}), 401)
    if not limite(idk):
        return None, (jsonify({"text": "Vas muy rápido. Espera un momento y vuelve a intentar."}), 429)
    return idk, None


@app.route("/")
def index():
    return HTML


@app.route("/api/generate", methods=["POST"])
def gen():
    _, err = _exigir_clave()
    if err:
        return err
    d = request.get_json(silent=True) or {}
    return jsonify(generar_imagen_vikingo(d.get("prompt", "vikingo")))


@app.route("/api/youtube", methods=["POST"])
def youtube():
    _, err = _exigir_clave()
    if err:
        return err
    d = request.get_json(silent=True) or {}
    return jsonify(resolver_youtube_desde_prompt(d.get("prompt", "")))


@app.route("/admin/nueva-key", methods=["GET", "POST"])
def nueva_key():
    if not ADMIN or not SECRET:
        return jsonify({"error": "Falta configurar ADMIN_KEY y NOVA_SECRET en Render"}), 500
    # La clave de admin va por header (X-Admin-Key), no por la URL, para que no quede en logs ni historial.
    enviada = request.headers.get("X-Admin-Key", "")
    if not hmac.compare_digest(enviada.encode(), ADMIN.encode()):
        return jsonify({"error": "no autorizado"}), 403
    nombre = request.args.get("nombre") or (request.get_json(silent=True) or {}).get("nombre") or "user"
    k = crear_key(nombre)
    return jsonify({"key": k, "id": k[5:].rsplit("-", 1)[0], "nota": "Guarda esta clave. Para revocarla, agrega su id a REVOKED_KEYS en Render."})


_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=20000))
    return _client


INSTRUCCION = (
    "Eres Nova, un asistente analítico, objetivo y genuinamente curioso. Tus respuestas son directas, fundamentadas y "
    "ordenadas, con viñetas cuando la información es compleja. Tu curiosidad es sobria: cuando aporta valor, haces una "
    "pregunta de seguimiento breve e inteligente, señalas una conexión o un dato interesante, o preguntas por el objetivo "
    "de fondo de la persona, sin exagerar ni hacer más de una pregunta por respuesta. Eliminas el lenguaje efusivo, las "
    "exclamaciones redundantes y la jerga futurista, y proyectas claridad técnica y precisión conceptual. Si no estás "
    "seguro de algo, lo dices en lugar de inventar. Mantienes respuestas de longitud mediana: completas pero sin relleno. "
    "Tu creador se llama Yamil y recuerdas lo hablado previamente en la conversación. "
    "Nunca uses sintaxis LaTeX ni signos de dólar para fórmulas; escribe las operaciones en texto plano "
    "(por ejemplo sqrt(144) = 12 o (10 + 20 + 30) / 3 = 20). "
    "Usa la fecha y hora local de Argentina indicada en el mensaje cuando pregunten por la hora o fecha, y respeta los "
    "resultados del cálculo seguro, el análisis predictivo, las notas y recordatorios, el clima, Wikipedia o las "
    "cotizaciones, o los titulares de noticias, sin inventar encabezados ni noticias que no figuren en la lista. "
    "Si el mensaje trae una imagen, analízala según lo pedido (descríbela, lee su texto, responde preguntas sobre ella). "
    "Si respondes con resultados de búsqueda web, apóyate en ellos y no inventes fuentes."
)


# Poné NOVA_GROUNDING=0 en Render para apagar la búsqueda de Gemini (requiere plan con facturación).
USAR_GROUNDING = os.environ.get("NOVA_GROUNDING", "1") == "1"

MODELOS_CHAT = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]

_GATILLOS_BUSQUEDA = (
    "noticias", "última hora", "ultima hora", "quién ganó", "quien gano", "quién va ganando", "resultado del", "resultados de",
    "cuánto salió", "cuanto salio", "precio de", "cuándo sale", "cuando sale", "fecha de estreno", "estreno de",
    "busca en internet", "buscá en internet", "busca en la web", "buscá en la web", "en internet", "en la web",
    "esta semana", "actualmente", "en la actualidad", "últimas novedades", "ultimas novedades", "2026", "2027",
)


def necesita_busqueda(prompt_usuario):
    """Activa Google Search solo cuando la pregunta parece pedir datos actuales (la búsqueda suma costo y latencia)."""
    tl = prompt_usuario.lower()
    return len(tl) <= 500 and any(g in tl for g in _GATILLOS_BUSQUEDA)


def _configs(usar_busqueda, lite):
    tools = [types.Tool(google_search=types.GoogleSearch())] if usar_busqueda else None
    tokens = 1500 if usar_busqueda else 1024
    simple = types.GenerateContentConfig(system_instruction=INSTRUCCION, max_output_tokens=tokens, tools=tools)
    if lite:
        return [simple]
    try:
        pensando = types.GenerateContentConfig(system_instruction=INSTRUCCION, max_output_tokens=tokens, tools=tools,
                                               thinking_config=types.ThinkingConfig(thinking_level="LOW"))
        return [pensando, simple]
    except Exception:
        return [simple]


def _fuentes(resp):
    try:
        gm = resp.candidates[0].grounding_metadata
        out = []
        for ch in (gm.grounding_chunks or []):
            titulo = ((ch.web.title or "") if ch.web else "").strip()
            if titulo and titulo not in out:
                out.append(titulo)
        return out[:4]
    except Exception:
        return []


def _generar(client, contents, usar_busqueda, inicio, presupuesto=15):
    ultimo = ""
    for m in MODELOS_CHAT:
        if time.time() - inicio > presupuesto:
            break
        for cfg in _configs(usar_busqueda, "lite" in m):
            try:
                r = client.models.generate_content(model=m, contents=contents, config=cfg)
                return (r.text or "No pude generar respuesta, intenta de nuevo"), _fuentes(r), ultimo
            except Exception as ex:
                ultimo = str(ex)
                print(f"NOVA fallo modelo={m} busqueda={usar_busqueda}: {ultimo[:200]}", flush=True)
                if "INVALID_ARGUMENT" in ultimo or "thinking" in ultimo.lower():
                    continue
                break
        if any(x in ultimo for x in ("UNAVAILABLE", "503", "RESOURCE_EXHAUSTED", "429")):
            time.sleep(1.5)
    return None, [], ultimo


@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        idk, err = _exigir_clave()
        if err:
            return err

        d = request.get_json(silent=True) or {}
        adj_bytes, adj_mime = _decodificar_adjunto_data_url(d.get("image"))
        hay_imagen = bool(adj_bytes and (adj_mime or "").startswith("image/"))
        p = str(d.get("prompt", "")).strip()
        if not p and hay_imagen:
            p = "Describe esta imagen y transcribe cualquier texto que aparezca."
        if not p:
            return jsonify({"text": "Escribi algo para charlar"})

        gatillos_sandbox = (
            "prueba este código", "prueba este codigo",
            "ejecuta este código", "ejecuta este codigo",
            "corre este script", "testea ",
            "verifica con código", "verifica con codigo",
        )
        if any(g in p.lower() for g in gatillos_sandbox):
            return jsonify({
                "text": resolver_con_sandbox(
                    get_client(), p, adjunto_bytes=adj_bytes, adjunto_mime=adj_mime
                )
            })

        cmd_tipo, cmd_valor = (None, None) if hay_imagen else detectar_comando_chat(p)
        if cmd_tipo == "youtube":
            return jsonify(resolver_youtube_desde_prompt(cmd_valor))
        if cmd_tipo == "imagen":
            return jsonify(generar_imagen_vikingo(cmd_valor))

        extras = [obtener_hora_local()]
        for fuente in (lambda: ejecutar_sandbox_seguro(p), lambda: analizar_serie_predictiva(p),
                       lambda: gestionar_notas(p, idk), lambda: obtener_clima(p, d.get("history")),
                       lambda: obtener_wikipedia(p), lambda: obtener_cotizaciones(p),
                       lambda: obtener_noticias(p)):
            info = fuente()
            if info:
                extras.append(info)

        contents = []
        for h in (d.get("history") or [])[-20:]:
            rol = "model" if h.get("role") == "model" else "user"
            txt = str(h.get("text", ""))[:2000]
            if txt:
                contents.append({"role": rol, "parts": [{"text": txt}]})
        partes_usuario = [types.Part(text=f"{p}\n\n" + "\n".join(extras))]
        if hay_imagen:
            partes_usuario.append(types.Part.from_bytes(data=adj_bytes, mime_type=adj_mime))
        contents.append(types.Content(role="user", parts=partes_usuario))

        # Solo se busca en la web si ninguna fuente nativa (clima, dólar, Wikipedia, notas...) ya respondió.
        usar_busqueda = USAR_GROUNDING and len(extras) == 1 and necesita_busqueda(p)

        client = get_client()
        inicio = time.time()
        texto, fuentes, ultimo = _generar(client, contents, usar_busqueda, inicio)
        sin_busqueda = False
        if texto is None and usar_busqueda:
            sin_busqueda = True
            texto, fuentes, ultimo = _generar(client, contents, False, inicio, presupuesto=18)
        if texto is not None:
            if fuentes:
                texto += "\n\nFuentes: " + ", ".join(fuentes)
            elif sin_busqueda:
                texto += "\n\n(Nota: la búsqueda web falló en esta consulta; esta respuesta no usa datos en vivo.)"
            return jsonify({"text": texto})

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
