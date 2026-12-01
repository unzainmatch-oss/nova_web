import os, base64, random, re, secrets, hmac, hashlib, time, sqlite3, statistics, math, ast
import subprocess, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template_string
import requests
from google import genai
from google.genai import types

app = Flask(__name__)
ZONA_AR = ZoneInfo("America/Argentina/Buenos_Aires")
DB_PATH = os.environ.get("NOVA_DB_PATH", "/tmp/nova_notas.db")
UA = {"User-Agent": "Mozilla/5.0 (compatible; NovaV32/1.0)"}

def db(sql, params=(), modo=None):
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        cur = conn.execute(sql, params)
        conn.commit()
        if modo == "all": return cur.fetchall()
        if modo == "id": return cur.lastrowid
        return cur.rowcount
    finally:
        conn.close()

db("CREATE TABLE IF NOT EXISTS notas (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT NOT NULL, contenido TEXT NOT NULL, creado_en TEXT NOT NULL)")

def obtener_hora_local():
    ahora = datetime.now(ZONA_AR)
    return f"Fecha y hora actual (America/Argentina/Buenos_Aires): {ahora.strftime('%d/%m/%Y %H:%M:%S')}."

def gestionar_notas(prompt_usuario, uid):
    t = prompt_usuario.strip(); tl = t.lower()
    for pat in (r"^(?:anota|anotá|guarda|guardá|recuérdame|recuerdame|recordame|recordá|crea una nota|agrega una nota)\s+(?:que\s+)?(.+)$", r"^(?:nota|recordatorio)\s*:\s*(.+)$",):
        m = re.match(pat, t, flags=re.IGNORECASE)
        if m and m.group(1).strip():
            texto = m.group(1).strip(); ahora = datetime.now(ZONA_AR).strftime("%d/%m/%Y %H:%M")
            nid = db("INSERT INTO notas (usuario_id, contenido, creado_en) VALUES (?, ?, ?)", (uid, texto, ahora), "id")
            return f"Nota guardada con ID #{nid}: '{texto}' ({ahora})."
    m = re.match(r"^(?:borra|borrá|elimina|eliminá|quita|quitá)\s+(?:la\s+)?nota\s+#?(\d+)$", tl)
    if m:
        nid = int(m.group(1)); n = db("DELETE FROM notas WHERE id = ? AND usuario_id = ?", (nid, uid))
        return f"Nota #{nid} eliminada." if n else f"No se encontró la nota #{nid}."
    if any(k in tl for k in ("borra mis notas","borrá mis notas","elimina mis notas","eliminá mis notas","limpia mis notas")):
        db("DELETE FROM notas WHERE usuario_id = ?", (uid,)); return "Todas tus notas eliminadas."
    if len(tl.split()) <= 6 and any(k in tl for k in ("mis notas","mis recordatorios","qué notas tengo","que notas tengo","lee mis notas","ver notas")):
        filas = db("SELECT id, contenido, creado_en FROM notas WHERE usuario_id = ? ORDER BY id DESC LIMIT 20", (uid,), "all")
        if not filas: return "No tienes notas guardadas."
        return "Notas guardadas:\n" + "\n".join(f"#{r[0]} ({r[2]}): {r[1]}" for r in filas)
    return None

def analizar_serie_predictiva(prompt_usuario):
    tl = prompt_usuario.lower(); gatillos = ("predice","predecir","proyecta","tendencia","pronostica","regresión","media móvil","analiza la serie","analiza los datos")
    if not any(g in tl for g in gatillos): return None
    valores = []
    for tok in re.findall(r"(?<![a-zA-Z0-9_])-?\d+(?:[.,]\d+)?", prompt_usuario):
        try:
            num = float(tok.replace(",", ".")); 
            if math.isfinite(num): valores.append(num)
        except: pass
    if len(valores) < 3: return None
    n = len(valores); promedio = statistics.mean(valores); desvio = statistics.stdev(valores) if n>1 else 0
    xs = list(range(n)); x_mean = statistics.mean(xs); denom = sum((x - x_mean) ** 2 for x in xs)
    pendiente = sum((x - x_mean) * (y - promedio) for x, y in zip(xs, valores)) / denom if denom else 0.0
    intercepto = promedio - pendiente * x_mean; proyeccion = [round(intercepto + pendiente * (n + k), 4) for k in range(3)]
    return f"Análisis n={n}: prom={round(promedio,4)}, mediana={round(statistics.median(valores),4)}, tendencia={'al alza' if pendiente>0 else 'a la baja' if pendiente<0 else 'estable'}, proy_3={proyeccion}."

_SANDBOX_NAMES = {"pi": math.pi, "e": math.e, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan, "log": math.log, "mean": statistics.mean, "median": statistics.median, "stdev": statistics.stdev, "min": min, "max": max, "abs": abs, "round": round,}
_BINOPS = {ast.Add: lambda a,b:a+b, ast.Sub: lambda a,b:a-b, ast.Mult: lambda a,b:a*b, ast.Div: lambda a,b:a/b if b!=0 else float("nan"), ast.Pow: lambda a,b:a**b,}
_UNARYOPS = {ast.UAdd: lambda a:+a, ast.USub: lambda a:-a}
def _eval_ast_node(node, pasos):
    if pasos[0]<=0: raise ValueError("limite")
    pasos[0]-=1
    if isinstance(node, ast.Expression): return _eval_ast_node(node.body, pasos)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int,float)): return node.value
    if isinstance(node, ast.Name) and node.id in _SANDBOX_NAMES: return _SANDBOX_NAMES[node.id]
    if isinstance(node, ast.UnaryOp): return _UNARYOPS[type(node.op)](_eval_ast_node(node.operand, pasos))
    if isinstance(node, ast.BinOp): return _BINOPS[type(node.op)](_eval_ast_node(node.left, pasos), _eval_ast_node(node.right, pasos))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name): return _SANDBOX_NAMES[node.func.id](*[_eval_ast_node(a,pasos) for a in node.args])
    raise ValueError("no permitido")
def ejecutar_sandbox_seguro(prompt_usuario):
    tl = prompt_usuario.lower()
    if not any(k in tl for k in ("calcula","calcular","resuelve","fórmula","formula")): return None
    candidato = prompt_usuario.split(":",1)[1].strip() if ":" in prompt_usuario else prompt_usuario.split("=")[-1].strip()
    if not candidato or len(candidato)>200: return None
    expr = candidato.replace("^","**").replace(",",".")
    if not re.fullmatch(r"[0-9a-zA-Z_+\-*/().\s*]+", expr): return None
    try:
        val = _eval_ast_node(ast.parse(expr, mode="eval"), [2500])
        return f"Cálculo: {expr} = {val}"
    except Exception as ex: return f"No se pudo evaluar: {ex}"

_IMPORTS_PROHIBIDOS = {"os","sys","subprocess","socket","shutil","requests","urllib","pickle","sqlite3"}
_LLAMADAS_PROHIBIDAS = {"eval","exec","compile","__import__","open","input","getattr","setattr","globals","locals"}
def analizar_estatico_python(codigo):
    try: arbol = ast.parse(codigo)
    except SyntaxError as ex: return {"ok":False,"detalle":f"SyntaxError línea {ex.lineno}: {ex.msg}"}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            for a in nodo.names:
                if a.name.split(".")[0] in _IMPORTS_PROHIBIDOS: return {"ok":False,"detalle":f"Import prohibido: {a.name}"}
        if isinstance(nodo, ast.ImportFrom) and (nodo.module or "").split(".")[0] in _IMPORTS_PROHIBIDOS: return {"ok":False,"detalle":f"Import prohibido: {nodo.module}"}
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in _LLAMADAS_PROHIBIDAS:
            if not (nodo.func.id=="open" and nodo.args and isinstance(nodo.args[0], ast.Constant) and str(nodo.args[0].value).startswith("adjunto")):
                return {"ok":False,"detalle":f"Llamada prohibida: {nodo.func.id}()"}
    return {"ok":True}
def _limites_proceso():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (3,3)); resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024,512*1024*1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (5*1024*1024,5*1024*1024)); os.setsid()
    except: pass
def _decodificar_adjunto_data_url(data_url, max_bytes=2000000):
    if not data_url or not data_url.startswith("data:"): return None,None
    try:
        cab, b64 = data_url.split(",",1); mime = cab.split(";")[0].replace("data:","") or "application/octet-stream"
        raw = base64.b64decode(b64, validate=True)
        if len(raw)>max_bytes: return None,None
        return raw,mime
    except: return None,None
def ejecutar_codigo_sandbox(codigo, timeout_seg=4, max_chars=2500, adjunto_bytes=None, adjunto_mime=None):
    est = analizar_estatico_python(codigo)
    if not est["ok"]: return {"ok":False,"returncode":-2,"stdout":"","stderr":est["detalle"],"metricas":"fallo estático"}
    runner = "import cProfile,io,math,os,pstats,runpy,sys,time,tracemalloc\nscript_path=sys.argv[1]\ntracemalloc.start()\npr=cProfile.Profile()\nt0=time.perf_counter()\npr.enable()\ntry:\n    runpy.run_path(script_path, run_name='__main__')\nfinally:\n    pr.disable()\n    dt_ms=(time.perf_counter()-t0)*1000.0\n    _,peak=tracemalloc.get_traced_memory()\n    tracemalloc.stop()\n    print(f'__METRICAS__|tiempo_ms={dt_ms:.2f}|pico_kb={peak/1024:.1f}')\n    s=io.StringIO();pstats.Stats(pr,stream=s).sort_stats('tottime').print_stats(5)\n    print('__PERFIL__|'+s.getvalue().replace(chr(10),' // ')[:900])\n"
    with tempfile.TemporaryDirectory() as tmpdir:
        ruta_script=os.path.join(tmpdir,"prueba.py"); ruta_runner=os.path.join(tmpdir,"runner.py")
        if adjunto_bytes:
            ext=".wav" if "wav" in (adjunto_mime or "") else ".bin"
            open(os.path.join(tmpdir,"adjunto"+ext),"wb").write(adjunto_bytes)
        open(ruta_script,"w",encoding="utf-8").write(codigo); open(ruta_runner,"w",encoding="utf-8").write(runner)
        env_limpio={"PATH":os.environ.get("PATH","/usr/bin:/bin"),"PYTHONIOENCODING":"utf-8","PYTHONDONTWRITEBYTECODE":"1"}
        try:
            proc=subprocess.run([sys.executable,"-I",ruta_runner,ruta_script], cwd=tmpdir, env=env_limpio, capture_output=True, text=True, timeout=timeout_seg, preexec_fn=_limites_proceso if os.name=="posix" else None)
            raw_out=proc.stdout or ""; met=""; perf=""; limp=[]
            for ln in raw_out.splitlines():
                if ln.startswith("__METRICAS__|"): met=ln.split("|",1)[1]
                elif ln.startswith("__PERFIL__|"): perf=ln.split("|",1)[1]
                else: limp.append(ln)
            resumen=met or "sin métricas"
            if perf: resumen+=f" | top: {perf}"
            return {"ok":proc.returncode==0,"returncode":proc.returncode,"stdout":"\n".join(limp)[:max_chars],"stderr":(proc.stderr or "")[:max_chars],"metricas":resumen[:1400]}
        except subprocess.TimeoutExpired: return {"ok":False,"returncode":-1,"stdout":"","stderr":f"Timeout {timeout_seg}s","metricas":f"Timeout {timeout_seg}s"}

def _extraer_bloque_python(texto):
    m=re.search(r"```(?:python)?\s*\n([\s\S]*?)```", texto or "", re.IGNORECASE)
    return m.group(1).strip() if m else (texto or "").strip()
def resolver_con_sandbox(client, prompt_usuario, max_intentos=3, adjunto_bytes=None, adjunto_mime=None):
    codigo_actual=""; ultimo=None
    for intento in range(1, max_intentos+1):
        if intento==1:
            entrada=f"Pedido: {prompt_usuario}\n\nEscribe solo código Python ejecutable, sin fences markdown, sin os/sys/subprocess. Usa print() para mostrar resultados."
        else:
            entrada=f"Pedido: {prompt_usuario}\nCódigo anterior:\n{codigo_actual}\nError:\n{ultimo['stderr'] or ultimo['stdout']}\n\nCorrige y devuelve solo código Python."
        resp=client.models.generate_content(model="gemini-2.0-flash", contents=entrada, config=types.GenerateContentConfig(max_output_tokens=1024))
        codigo_actual=_extraer_bloque_python(resp.text or "")
        if not codigo_actual: return "No se pudo generar código."
        ultimo=ejecutar_codigo_sandbox(codigo_actual, adjunto_bytes=adjunto_bytes, adjunto_mime=adjunto_mime)
        if ultimo["ok"]:
            return f"Ejecución OK (intento {intento}):\n{ultimo['stdout']}\nMétricas: {ultimo['metricas']}\n\nCódigo:\n```python\n{codigo_actual}\n```"
    return f"Falló tras {max_intentos} intentos. Último error: {ultimo['stderr']}\nCódigo:\n{codigo_actual}"

HTML = r"""
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova V32</title>
<style>
body{background:#0f1115;color:#e2e8f0;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#181b22;border-bottom:1px solid #2a3441;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:8px;padding:8px;background:#181b22;border-bottom:1px solid #2a3441;flex-wrap:wrap}
.tool-btn{background:#1a212b;border:1px solid #2a3441;color:#e2e8f0;padding:8px 16px;border-radius:20px;cursor:pointer}
.chat{padding:10px;padding-bottom:140px}
.msg{max-width:96%;padding:10px 14px 22px 14px;border-radius:16px;margin:8px 0;white-space:pre-wrap;word-wrap:break-word;position:relative}
.user{background:#1e293b;margin-left:auto;border:1px solid #334155}
.bot{background:#1a212b;border:1px solid #2a3441}
.time{position:absolute;bottom:4px;right:10px;font-size:11px;color:#94a3b8}
.thinking{color:#94a3b8;border:1px solid #3b82f6;animation:pulso 1.2s infinite}
@keyframes pulso{0%,100%{box-shadow:0 0 4px rgba(59,130,246,0.2)}50%{box-shadow:0 0 12px rgba(59,130,246,0.5)}}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#181b22;border-top:1px solid #2a3441;align-items:center}
input[type=text]{flex:1;min-width:0;background:#1a212b;border:1px solid #2a3441;border-radius:12px;padding:10px;color:#e2e8f0}
#reactorWrap{display:flex;justify-content:center;padding:6px 0;background:#0f1115}
#reactor{width:120px;height:120px}
.mic-on{background:#ef4444!important}
.video-wrap{width:100%;aspect-ratio:16/9;background:#0f1115;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe{width:100%;height:100%;border:none}
.netflix-card{position:relative;width:100%;height:230px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #2a3441}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-overlay{position:absolute;inset:0;background:linear-gradient(to top, rgba(15,17,21,0.85), transparent)}
.netflix-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:68px;height:68px;background:rgba(59,130,246,0.9);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:32px;border:3px solid #e2e8f0}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#0f1115;z-index:9999;overflow-y:auto}
.cine-top{height:80px;background:#181b22;display:flex;align-items:center;justify-content:center;border-bottom:1px solid #2a3441}
.bulb-btn{width:70px;height:70px;background:#1a212b;border:3px solid #2a3441;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;opacity:0.6;cursor:pointer}
.bulb-btn.encendido{border-color:#3b82f6;opacity:1;box-shadow:0 0 18px rgba(59,130,246,0.7)}
.cine-video-wrap{width:100%;aspect-ratio:16/9;background:#0f1115}
.cine-video-wrap iframe{width:100%;height:100%;border:none}
.cine-info{padding:14px;background:#181b22}
.cine-title{color:#e2e8f0;font-weight:bold;font-size:18px;margin-bottom:12px}
.cine-btn{width:200px;padding:10px;border-radius:20px;border:1px solid #3b82f6;font-weight:bold;margin-bottom:10px;display:block;text-align:center;cursor:pointer}
.cine-btn-blue{background:#3b82f6;color:#e2e8f0}
.cine-btn-pink{background:#1e293b;color:#e2e8f0}
.cine-box{margin-top:14px;padding:16px;border-radius:16px;background:#1a212b;border:1px solid #2a3441}
</style></head><body>
<div class="header"><b>NOVA V32</b><button style="background:#3b82f6;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);localStorage.setItem('novamodo','chat');location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button><select id="vozSelect" style="background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:6px;max-width:130px"></select></div>
<div id="reactorWrap"><canvas id="reactor" width="240" height="240"></canvas></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay"><div class="cine-top"><div class="bulb-btn" id="bulbBtn" onclick="prenderYSalir()">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div><div class="cine-info"><div class="cine-title" id="cineTitle">video</div><div class="cine-btn cine-btn-blue">🎬 CINE</div><div class="cine-btn cine-btn-pink" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">⛶ LLENO</div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*,.wav,.obj,.stl,.bin" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">📷</button><button id="micBtn" onclick="toggleEscucha()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">🎤</button><button id="vozBtn" onclick="toggleVoz()" style="background:#1a212b;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:1px solid #2a3441">🔊</button><input id="txt" type="text" placeholder="Escribir..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let archivoBase64=null, modo=localStorage.getItem('novamodo')||'chat', historial=[];
try{ historial=JSON.parse(localStorage.getItem('hist')||'[]'); }catch(e){ historial=[]; }
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function limpiarTexto(t){ return String(t||'').replace(/\$\$([\s\S]*?)\$\$/g,'$1').replace(/\$([^$\n]*\\[^$\n]*)\$/g,'$1').replace(/\*\*(.+?)\*\*/g,'$1').replace(/^\s*\*\s+/gm,'• '); }
function setTool(t){ modo=t; localStorage.setItem('novamodo',t); addMsg('Modo '+t,'bot',null,null,null,null,false); }
function reducirImagen(src,max){ return new Promise(res=>{ const im=new Image(); im.onload=()=>{ const k=Math.min(1,max/Math.max(im.width,im.height)); const c=document.createElement('canvas'); c.width=Math.round(im.width*k); c.height=Math.round(im.height*k); c.getContext('2d').drawImage(im,0,0,c.width,c.height); res(c.toDataURL('image/jpeg',0.85)); }; im.onerror=()=>res(src); im.src=src; }); }
async function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=async e=>{ const esImg=(f.type||'').startsWith('image/'); archivoBase64=esImg?await reducirImagen(e.target.result,1280):e.target.result; addMsg(esImg?'Foto cargada':'Archivo: '+f.name,'user',null,null,esImg?archivoBase64:null); }; r.readAsDataURL(f); i.value=''; }
function openCine(id,title){ document.getElementById('bulbBtn').classList.remove('encendido'); document.getElementById('cineTitle').innerText=title||'video'; document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+encodeURIComponent(id)+'?autoplay=1&hl=es&modestbranding=1&rel=0" allowfullscreen></iframe>'; document.getElementById('cinemaOverlay').style.display='block'; document.body.style.overflow='hidden'; }
function prenderYSalir(){ document.getElementById('bulbBtn').classList.add('encendido'); setTimeout(()=>{ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.body.style.overflow='auto'; },220); }
function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true){
  ts=ts||Date.now(); const t=limpiarTexto(text);
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=t; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; const fr=document.createElement('iframe'); fr.src='https://www.youtube-nocookie.com/embed/'+encodeURIComponent(videoId)+'?hl=es&modestbranding=1&rel=0'; fr.allowFullscreen=true; w.appendChild(fr); d.appendChild(w); const a=document.createElement('div'); a.style.display='flex'; a.style.gap='8px'; a.style.marginTop='8px'; const b1=document.createElement('button'); b1.className='mini-btn'; b1.innerText='🎬 CINE'; b1.onclick=()=>openCine(videoId,t); const b2=document.createElement('button'); b2.className='mini-btn'; b2.innerText='⛶ LLENO'; b2.onclick=()=>w.requestFullscreen(); a.appendChild(b1); a.appendChild(b2); d.appendChild(a); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="https://img.youtube.com/vi/'+encodeURIComponent(v.id)+'/hqdefault.jpg"><div class="netflix-overlay"></div><div class="netflix-play">▶</div>'; c.onclick=()=>openCine(v.id, v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; im.style.marginTop='8px'; d.appendChild(im); }
  const hh=document.createElement('div'); hh.className='time'; hh.innerText=hora(ts); d.appendChild(hh);
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
  if(persistir){ mensajes.push({text:t,who:who,videoId:videoId,videos:videos,hasImg:!!img,ts:ts}); guardar(); }
}
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64)return;
  let headers={'Content-Type':'application/json'};
  let k=(localStorage.getItem('novakey')||'').trim();
  if(!k){ k=(window.prompt('Pega tu clave Nova (empieza con nova-)')||'').trim(); if(!k){ addMsg('Necesitas clave Nova','bot'); return; } localStorage.setItem('novakey',k); }
  headers['x-api-key']=k; addMsg(t||'Generar','user',null,null,archivoBase64); document.getElementById('txt').value='';
  let e=modo==='vikingo'?'/api/generate':(modo==='chat'?'/api/chat':'/api/youtube');
  const th=document.createElement('div'); th.className='msg bot thinking'; th.innerHTML='Nova está pensando...'; document.getElementById('chat').appendChild(th); window.scrollTo(0,document.body.scrollHeight); setEstado('pensando');
  try{
    const r=await fetch(e,{method:'POST',headers:headers,body:JSON.stringify({prompt:t,image:archivoBase64,history:modo==='chat'?historial:[]})});
    const data=await r.json(); th.remove(); if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null); setEstado('idle'); if(data.text) hablar(data.text);
    if(modo==='chat' && r.ok && data.text && !data.text.startsWith('Error')){ historial.push({role:'user',text:t||'[foto]'},{role:'model',text:data.text}); historial=historial.slice(-20); localStorage.setItem('hist',JSON.stringify(historial)); }
  }catch(err){ th.remove(); setEstado('idle'); addMsg('Servidor despertando, intenta de nuevo.','bot'); }
  archivoBase64=null;
}
let estadoNova='idle', colorNova='#3b82f6', vozOn=localStorage.getItem('novavoz')!=='0', vozElegida=localStorage.getItem('novavoz_nombre')||'', voces=[], escuchando=false, reconocedor=null;
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
function setEstado(e){ estadoNova=e; }
(function(){ const c=document.getElementById('reactor'), g=c.getContext('2d'); let t=0; function dibujar(){ t+=0.02; const w=c.width,cx=w/2,cy=w/2; const col={idle:colorNova,escuchando:'#22c55e',pensando:'#f59e0b',hablando:'#ef4444'}[estadoNova]||colorNova; const v={idle:0.5,escuchando:1.5,pensando:3,hablando:2}[estadoNova]||0.5; const pulso=1+0.06*Math.sin(t*v*3); g.clearRect(0,0,w,w); g.shadowColor=col; g.shadowBlur=18; g.strokeStyle=col; g.lineWidth=3; for(let i=0;i<3;i++){ const r=(40+i*26)*pulso; const ang=t*v*(i%2?-1:1)+i; g.beginPath(); g.arc(cx,cy,r,ang,ang+Math.PI*1.3); g.stroke(); } g.beginPath(); g.arc(cx,cy,18*pulso,0,Math.PI*2); g.fillStyle=col; g.globalAlpha=0.85; g.fill(); g.globalAlpha=1; requestAnimationFrame(dibujar); } dibujar(); })();
function cargarVoces(){ voces=speechSynthesis.getVoices(); const sel=document.getElementById('vozSelect'); if(!sel)return; sel.innerHTML=''; const es=voces.filter(v=>v.lang.toLowerCase().includes('es')); const lista=es.length?es:voces; lista.forEach(v=>{ const o=document.createElement('option'); o.value=v.name; o.textContent=v.name.replace('Google ','').slice(0,22)+` (${v.lang})`; if(v.name===vozElegida) o.selected=true; sel.appendChild(o); }); if(!vozElegida && lista[0]){ vozElegida=lista[0].name; localStorage.setItem('novavoz_nombre',vozElegida); } }
if(window.speechSynthesis){ speechSynthesis.onvoiceschanged=cargarVoces; setTimeout(cargarVoces,600); }
function hablar(textoCompleto){
  if(!vozOn||!window.speechSynthesis||!textoCompleto) return;
  speechSynthesis.cancel();
  const limpio=String(textoCompleto).replace(/https?:\/\/\S+/g,' ').replace(/\n+/g,'. ');
  const frases=limpio.match(/[^.!?]+[.!?]+|[^.!?]+$/g)||[limpio];
  let i=0;
  function siguiente(){
    if(i>=frases.length){ setEstado('idle'); return; }
    const parte=frases[i].trim(); if(!parte){ i++; siguiente(); return; }
    const u=new SpeechSynthesisUtterance(parte); u.lang='es-AR';
    const vozObj=voces.find(v=>v.name===vozElegida); if(vozObj) u.voice=vozObj;
    u.rate=1.0; u.onstart=()=>setEstado('hablando'); u.onend=()=>{ i++; siguiente(); }; u.onerror=()=>{ i++; siguiente(); };
    speechSynthesis.speak(u);
  }
  siguiente();
}
function toggleVoz(){ vozOn=!vozOn; localStorage.setItem('novavoz',vozOn?'1':'0'); document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇'; if(!vozOn) speechSynthesis.cancel(); }
document.getElementById('vozSelect')?.addEventListener('change', e=>{ vozElegida=e.target.value; localStorage.setItem('novavoz_nombre',vozElegida); if(vozOn) hablar("Hola señor, esta es mi nueva voz."); });
function toggleEscucha(){
  if(!SR){ addMsg('Usa Chrome para voz','bot',null,null,null,null,false); return; }
  if(escuchando){ reconocedor.stop(); return; }
  if(window.speechSynthesis) speechSynthesis.cancel();
  const mic=document.getElementById('micBtn'); reconocedor=new SR(); reconocedor.lang='es-AR'; reconocedor.interimResults=false;
  reconocedor.onstart=()=>{ escuchando=true; setEstado('escuchando'); mic.classList.add('mic-on'); };
  reconocedor.onend=()=>{ escuchando=false; if(estadoNova==='escuchando') setEstado('idle'); mic.classList.remove('mic-on'); };
  reconocedor.onerror=()=>{ escuchando=false; setEstado('idle'); mic.classList.remove('mic-on'); };
  reconocedor.onresult=e=>{ document.getElementById('txt').value=e.results[0][0].transcript; enviar(); };
  reconocedor.start();
}
document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';
window.onload=()=>{
  try{ localStorage.removeItem('chat'); }catch(e){}
  if(mensajes.length===0){ addMsg('Hola señor, como esta hoy','bot',null,null,null,null,false); }
  mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?' 📷':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false));
};
</script></body></html>
"""

def buscar_youtube(q):
    try:
        url="https://www.youtube.com/results?search_query="+requests.utils.quote(q)
        r=requests.get(url,timeout=8,headers={"User-Agent":"Mozilla/5.0"})
        uniq=[]; 
        for i in re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text):
            if i not in uniq: uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i,"title":q} for i in uniq]
    except: return []

def generar_imagen_vikingo(p):
    prompt_img=(p or "vikingo").strip() or "vikingo"
    try:
        url="https://image.pollinations.ai/prompt/"+requests.utils.quote(prompt_img+", viking cinematic")+f"?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url,timeout=25,headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            return {"text":f"Vikingo: {prompt_img}","image":"data:image/jpeg;base64,"+base64.b64encode(r.content).decode()}
    except: pass
    return {"text":f"Vikingo: {prompt_img}","image":None}

def resolver_youtube_desde_prompt(prompt):
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m: return {"text":"Reproduciendo","videoId":m.group(1)}
    if prompt.strip():
        res=buscar_youtube(prompt)
        if res: return {"text":f"{len(res)} videos","videos":res}
    return {"text":"Escribi que buscar"}

def detectar_comando_chat(prompt):
    t=prompt.strip(); tl=t.lower()
    m_url=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", t)
    if m_url: return ("youtube", m_url.group(1))
    if "youtube" in tl or "un video" in tl:
        limpio=re.sub(r"^(?:puedes\s+|podés\s+|por\s+favor\s+)*(?:busca(?:r)?\s+(?:en\s+)?youtube|youtube|pon(?:er)?\s+(?:un\s+)?video|busca(?:r)?\s+(?:un\s+)?video).*?(?:de|sobre)?\s*","",tl).strip(" ?¿!.")
        if limpio: return ("youtube", limpio)
    if tl.startswith("vikingo") or any(k in tl for k in ("genera una imagen","crea una imagen","dibuja ","imagen de ")):
        limpio_img=re.sub(r"^(?:puedes\s+|podés\s+|por\s+favor\s+)*(?:genera(?:r)?\s+(?:una\s+)?imagen|crea(?:r)?\s+(?:una\s+)?imagen|dibuja|imagen|vikingo).*?(?:de|con|sobre)?\s*","",tl).strip(" ?¿!.")
        return ("imagen", limpio_img or "vikingo")
    return (None,None)

CLIMA_CODIGOS={0:"despejado",1:"mayormente despejado",2:"parcialmente nublado",3:"nublado",45:"niebla",61:"lluvia débil",63:"lluvia moderada",65:"lluvia fuerte",80:"chubascos",95:"tormenta"}
_CLIMA_CACHE={}
def obtener_clima(prompt_usuario, history=None):
    if not any(k in prompt_usuario.lower() for k in ("clima","temperatura","lluvia","pronóstico","calor","frío","humedad","viento")): return None
    try:
        lat,lon,lugar=-26.1849,-58.1731,"Formosa, AR"
        url=f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m&timezone=auto"
        r=requests.get(url,timeout=6,headers=UA); cur=(r.json() or {}).get("current") or {}
        if "temperature_2m" in cur:
            estado=CLIMA_CODIGOS.get(cur.get("weather_code"),"variable")
            return f"Clima {lugar}: {estado}, {cur.get('temperature_2m')}°C, sens {cur.get('apparent_temperature')}°C, hum {cur.get('relative_humidity_2m')}%, viento {cur.get('wind_speed_10m')} km/h."
    except: pass
    return None

_WIKI_CACHE={}
def obtener_wikipedia(prompt_usuario):
    t=prompt_usuario.lower().strip(); tema=None
    for g in ("qué es ","que es ","quién es ","quien es ","definición de ","wikipedia "):
        if t.startswith(g): tema=prompt_usuario[len(g):].strip(" ?¿!."); break
    if not tema: return None
    try:
        r=requests.get("https://es.wikipedia.org/api/rest_v1/page/summary/"+requests.utils.quote(tema),timeout=6,headers={"User-Agent":"NovaV32"})
        data=r.json() or {}; ex=(data.get("extract") or "").strip()
        if ex: return f"Wikipedia ({data.get('title') or tema}): {ex[:900]}"
    except: return None

_DOLAR_CACHE={"ts":0,"texto":None}
def obtener_cotizaciones(prompt_usuario):
    if not any(p in prompt_usuario.lower() for p in ("dólar","dolar","cotización","tipo de cambio","divisa")): return None
    ahora=time.time()
    if _DOLAR_CACHE["texto"] and ahora-_DOLAR_CACHE["ts"]<180: return _DOLAR_CACHE["texto"]
    try:
        r=requests.get("https://dolarapi.com/v1/dolares",timeout=6,headers=UA); items=r.json() or []
        partes=[f"{it.get('nombre')}: ${it.get('venta')}" for it in items[:5]]
        txt="Dólar: "+" | ".join(partes); _DOLAR_CACHE.update(ts=ahora,texto=txt); return txt
    except: return None

SECRET=os.environ.get("NOVA_SECRET",""); ADMIN=os.environ.get("ADMIN_KEY","")
REVOCADAS=set(x.strip() for x in os.environ.get("REVOKED_KEYS","").split(",") if x.strip()); USOS={}
def _firmar(idk): return hmac.new(SECRET.encode(), idk.encode(), hashlib.sha256).hexdigest()[:20]
def crear_key(nombre):
    nombre=re.sub(r"[^a-z0-9]","",str(nombre).lower())[:12] or "user"; idk=nombre+"-"+secrets.token_hex(4); return "nova-"+idk+"-"+_firmar(idk)
def key_valida(k):
    if not SECRET or not k or not k.startswith("nova-"): return None
    partes=k[5:].split("-")
    if len(partes)!=3: return None
    idk=partes[0]+"-"+partes[1]
    if not hmac.compare_digest(partes[2].encode(), _firmar(idk).encode()): return None
    if idk in REVOCADAS: return None
    return idk
def limite(idk, maxn=12, ventana=60):
    ahora=time.time(); lst=[t for t in USOS.get(idk,[]) if ahora-t<ventana]
    if len(lst)>=maxn: USOS[idk]=lst; return False
    lst.append(ahora); USOS[idk]=lst; return True
def _exigir_clave():
    if not SECRET: return None,(jsonify({"text":"Falta NOVA_SECRET"}),500)
    idk=key_valida((request.headers.get("x-api-key") or "").strip())
    if not idk: return None,(jsonify({"text":"Clave inválida"}),401)
    if not limite(idk): return None,(jsonify({"text":"Vas rápido"}),429)
    return idk,None

@app.route("/")
def index(): return render_template_string(HTML)
@app.errorhandler(404)
def not_found(e): return render_template_string(HTML),200
@app.route("/<path:path>")
def catch_all(path): return render_template_string(HTML)

@app.route("/api/generate", methods=["POST"])
def gen():
    _,err=_exigir_clave()
    if err: return err
    d=request.get_json(silent=True) or {}
    return jsonify(generar_imagen_vikingo(d.get("prompt","vikingo")))

@app.route("/api/youtube", methods=["POST"])
def youtube():
    _,err=_exigir_clave()
    if err: return err
    d=request.get_json(silent=True) or {}
    return jsonify(resolver_youtube_desde_prompt(d.get("prompt","")))

@app.route("/admin/nueva-key", methods=["GET","POST"])
def nueva_key():
    if not ADMIN or not SECRET: return jsonify({"error":"Falta ADMIN_KEY y NOVA_SECRET"}),500
    enviada=request.headers.get("X-Admin-Key","")
    if not hmac.compare_digest(enviada.encode(), ADMIN.encode()): return jsonify({"error":"no autorizado"}),403
    nombre=request.args.get("nombre") or (request.get_json(silent=True) or {}).get("nombre") or "user"
    k=crear_key(nombre); return jsonify({"key":k,"id":k[5:].rsplit("-",1)[0]})

_client=None
def get_client():
    global _client
    if _client is None: _client=genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=20000))
    return _client

INSTRUCCION="Eres Nova, asistente serio, preciso y analítico. Hablas en español sobrio. Tu creador es Yamil. Respuestas de 3 a 6 oraciones, sin LaTeX con $. Usa hora local. Respeta datos de sandbox, clima, wiki, dolar, notas."
MODELOS_CHAT=["gemini-2.5-flash-lite","gemini-2.0-flash","gemini-2.0-flash-lite"]

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        idk,err=_exigir_clave()
        if err: return err
        d=request.get_json(silent=True) or {}; adj_bytes,adj_mime=_decodificar_adjunto_data_url(d.get("image"))
        hay_imagen=bool(adj_bytes and (adj_mime or "").startswith("image/"))
        p=str(d.get("prompt","")).strip()
        if not p and hay_imagen: p="Describe esta imagen."
        if not p: return jsonify({"text":"Escribi algo"})
        if any(g in p.lower() for g in ("prueba este código","ejecuta este código","corre este script","testea ")):
            return jsonify({"text":resolver_con_sandbox(get_client(), p, adjunto_bytes=adj_bytes, adjunto_mime=adj_mime)})
        cmd_tipo,cmd_valor=(None,None) if hay_imagen else detectar_comando_chat(p)
        if cmd_tipo=="youtube": return jsonify(resolver_youtube_desde_prompt(cmd_valor))
        if cmd_tipo=="imagen": return jsonify(generar_imagen_vikingo(cmd_valor))
        extras=[obtener_hora_local()]
        for fuente in (lambda: ejecutar_sandbox_seguro(p), lambda: analizar_serie_predictiva(p), lambda: gestionar_notas(p,idk), lambda: obtener_clima(p), lambda: obtener_wikipedia(p), lambda: obtener_cotizaciones(p)):
            info=fuente()
            if info: extras.append(info)
        contents=[]
        for h in (d.get("history") or [])[-20:]:
            rol="model" if h.get("role")=="model" else "user"; txt=str(h.get("text",""))[:2000]
            if txt: contents.append({"role":rol,"parts":[{"text":txt}]})
        partes_usuario=[types.Part(text=f"{p}\n\n"+"\n".join(extras))]
        if hay_imagen: partes_usuario.append(types.Part.from_bytes(data=adj_bytes, mime_type=adj_mime))
        contents.append(types.Content(role="user", parts=partes_usuario))
        client=get_client(); texto=None; ultimo=""
        for m in MODELOS_CHAT:
            try:
                cfg=types.GenerateContentConfig(system_instruction=INSTRUCCION, max_output_tokens=1024)
                r=client.models.generate_content(model=m, contents=contents, config=cfg)
                texto=r.text; break
            except Exception as ex: ultimo=str(ex)
        if texto is None: return jsonify({"text":f"Error: {ultimo[:300]}"}),500
        return jsonify({"text":texto})
    except Exception as ex: return jsonify({"text":f"Error: {ex}"}),500

if __name__=="__main__": app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))