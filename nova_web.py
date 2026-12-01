import os, base64, random, re, secrets, hmac, hashlib, time, sqlite3, statistics, math, ast, operator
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
# La ejecución de código es riesgosa en un servidor público. Queda apagada salvo que pongas NOVA_ALLOW_CODE=1 en Render.
PERMITIR_CODIGO = os.environ.get("NOVA_ALLOW_CODE", "0") == "1"

def db(sql, params=(), modo=None):
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        cur = conn.execute(sql, params); conn.commit()
        if modo=="all": return cur.fetchall()
        if modo=="id": return cur.lastrowid
        return cur.rowcount
    finally: conn.close()

db("CREATE TABLE IF NOT EXISTS notas (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT NOT NULL, contenido TEXT NOT NULL, creado_en TEXT NOT NULL)")

def obtener_hora_local():
    ahora = datetime.now(ZONA_AR)
    return f"Fecha y hora actual (America/Argentina/Buenos_Aires): {ahora.strftime('%d/%m/%Y %H:%M:%S')}."

def gestionar_notas(prompt_usuario, uid):
    t=prompt_usuario.strip(); tl=t.lower()
    for pat in (r"^(?:anota|anotá|guarda|guardá|recuérdame|recordame|crea una nota)\s+(?:que\s+)?(.+)$", r"^(?:nota|recordatorio)\s*:\s*(.+)$"):
        m=re.match(pat,t,flags=re.IGNORECASE)
        if m and m.group(1).strip():
            texto=m.group(1).strip(); ahora=datetime.now(ZONA_AR).strftime("%d/%m/%Y %H:%M")
            nid=db("INSERT INTO notas (usuario_id, contenido, creado_en) VALUES (?,?,?)",(uid,texto,ahora),"id")
            return f"Nota #{nid}: '{texto}' ({ahora})."
    m=re.match(r"^(?:borra|elimina)\s+(?:la\s+)?nota\s+#?(\d+)$", tl)
    if m:
        nid=int(m.group(1)); n=db("DELETE FROM notas WHERE id=? AND usuario_id=?",(nid,uid))
        return f"Nota #{nid} eliminada." if n else f"No existe nota #{nid}."
    if any(k in tl for k in ("borra mis notas","elimina mis notas")):
        db("DELETE FROM notas WHERE usuario_id=?",(uid,)); return "Notas eliminadas."
    if len(tl.split())<=6 and any(k in tl for k in ("mis notas","ver notas","mis recordatorios")):
        filas=db("SELECT id,contenido,creado_en FROM notas WHERE usuario_id=? ORDER BY id DESC LIMIT 20",(uid,),"all")
        if not filas: return "No tenés notas."
        return "Notas:\n"+"\n".join(f"#{r[0]} ({r[2]}): {r[1]}" for r in filas)
    return None

def analizar_serie_predictiva(p):
    if not any(k in p.lower() for k in ("predice","tendencia","proyecta","analiza")): return None
    vals=[float(t.replace(",",".")) for t in re.findall(r"-?\d+(?:[.,]\d+)?", p) if t.replace(",",".").replace("-","").replace(".","").isdigit()]
    if len(vals)<3: return None
    prom=statistics.mean(vals); pend=(vals[-1]-vals[0])/len(vals)
    return f"Análisis n={len(vals)} prom={round(prom,2)} tendencia={'alza' if pend>0 else 'baja'}"

# ---------- Calculadora segura (sin eval) ----------
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv,
    ast.Pow: operator.pow,
}
_UNARIOS = {ast.USub: operator.neg, ast.UAdd: operator.pos}
_CONSTANTES = {"pi": math.pi, "e": math.e}
_FUNCS = {
    "sqrt": math.sqrt, "abs": abs, "round": round, "min": min, "max": max,
    "mean": lambda *a: statistics.mean(a),
}

def _eval_nodo(n):
    if isinstance(n, ast.Expression): return _eval_nodo(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return n.value
    if isinstance(n, ast.Name) and n.id in _CONSTANTES: return _CONSTANTES[n.id]
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        a = _eval_nodo(n.left); b = _eval_nodo(n.right)
        if isinstance(n.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
            raise ValueError("potencia demasiado grande")
        return _OPS[type(n.op)](a, b)
    if isinstance(n, ast.UnaryOp) and type(n.op) in _UNARIOS:
        return _UNARIOS[type(n.op)](_eval_nodo(n.operand))
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
        return _FUNCS[n.func.id](*[_eval_nodo(x) for x in n.args])
    raise ValueError("expresión no permitida")

def ejecutar_sandbox_seguro(p):
    if not any(k in p.lower() for k in ("calcula","resuelve","formula")): return None
    try:
        if ":" in p: expr = p.split(":")[-1]
        else: expr = re.sub(r"^\s*(calcula|resuelve|formula)\w*\s*", "", p, flags=re.IGNORECASE)
        expr = expr.strip().replace("^", "**").replace(",", ".")[:100]
        val = _eval_nodo(ast.parse(expr, mode="eval"))
        return f"Cálculo: {expr} = {val}"
    except Exception:
        return None

# ---------- Ejecución de código (desactivada por defecto) ----------
_IMPORTS_PROHIBIDOS={"os","sys","subprocess","socket","requests","urllib","pickle","sqlite3","importlib","ctypes","shutil","builtins"}
_LLAMADAS_PROHIBIDAS={"__import__","eval","exec","compile","open","getattr","setattr","delattr","globals","locals","vars"}
def analizar_estatico_python(codigo):
    try: arbol=ast.parse(codigo)
    except SyntaxError as ex: return {"ok":False,"detalle":f"SyntaxError {ex.lineno}: {ex.msg}"}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import) and any(a.name.split(".")[0] in _IMPORTS_PROHIBIDOS for a in nodo.names): return {"ok":False,"detalle":"Import prohibido"}
        if isinstance(nodo, ast.ImportFrom) and (nodo.module or "").split(".")[0] in _IMPORTS_PROHIBIDOS: return {"ok":False,"detalle":"Import prohibido"}
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in _LLAMADAS_PROHIBIDAS: return {"ok":False,"detalle":f"Llamada prohibida: {nodo.func.id}"}
        if isinstance(nodo, ast.Attribute) and nodo.attr.startswith("__"): return {"ok":False,"detalle":"Atributo prohibido"}
    return {"ok":True}
def _limites_proceso():
    try:
        import resource; resource.setrlimit(resource.RLIMIT_CPU,(3,3)); resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024)); os.setsid()
    except: pass
def _decodificar_adjunto_data_url(data_url):
    if not data_url or not data_url.startswith("data:"): return None,None
    try: cab,b64=data_url.split(",",1); mime=cab.split(";")[0].replace("data:",""); raw=base64.b64decode(b64); return raw,mime
    except: return None,None
def ejecutar_codigo_sandbox(codigo, timeout_seg=4):
    est=analizar_estatico_python(codigo)
    if not est["ok"]: return {"ok":False,"stdout":"","stderr":est["detalle"],"metricas":"fallo"}
    runner="import runpy,sys,time,tracemalloc; tracemalloc.start(); t0=time.perf_counter(); runpy.run_path(sys.argv[1],run_name='__main__'); dt=(time.perf_counter()-t0)*1000; _,pk=tracemalloc.get_traced_memory(); print(f'__METRICAS__|{dt:.1f}ms|{pk/1024:.1f}kb')"
    with tempfile.TemporaryDirectory() as tmpdir:
        rs=os.path.join(tmpdir,"prueba.py"); rr=os.path.join(tmpdir,"runner.py")
        open(rs,"w",encoding="utf-8").write(codigo); open(rr,"w").write(runner)
        try:
            proc=subprocess.run([sys.executable,"-I",rr,rs], cwd=tmpdir, capture_output=True, text=True, timeout=timeout_seg, preexec_fn=_limites_proceso if os.name=="posix" else None)
            out=proc.stdout; met=""; limp=[]
            for ln in out.splitlines():
                if "__METRICAS__" in ln: met=ln
                else: limp.append(ln)
            return {"ok":proc.returncode==0,"stdout":"\n".join(limp)[:2000],"stderr":proc.stderr[:1000],"metricas":met}
        except subprocess.TimeoutExpired: return {"ok":False,"stdout":"","stderr":f"Timeout {timeout_seg}s","metricas":"timeout"}
def resolver_con_sandbox(client,p):
    codigo=client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"Escribí solo código Python para: {p}. Sin markdown.").text or ""
    codigo=codigo.replace("```python","").replace("```","").strip()
    res=ejecutar_codigo_sandbox(codigo)
    return f"{'OK' if res['ok'] else 'Error'}: {res['stdout'] or res['stderr']} | {res['metricas']}\n```python\n{codigo}\n```"

def buscar_youtube(q):
    try:
        url="https://www.youtube.com/results?search_query="+requests.utils.quote(q)
        r=requests.get(url,timeout=8,headers={"User-Agent":"Mozilla/5.0"})
        uniq=[]
        for i in re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text):
            if i not in uniq: uniq.append(i)
            if len(uniq)>=8: break
        return [{"id":i,"title":q} for i in uniq]
    except: return []
def generar_imagen_vikingo(p):
    try:
        url="https://image.pollinations.ai/prompt/"+requests.utils.quote((p or "vikingo")+", viking cinematic")+f"?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url,timeout=25,headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            return {"text":f"Vikingo: {p}","image":"data:image/jpeg;base64,"+base64.b64encode(r.content).decode()}
    except: pass
    return {"text":f"Vikingo: {p}","image":None}
def resolver_youtube_desde_prompt(prompt):
    m=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", prompt)
    if m: return {"text":"Reproduciendo","videoId":m.group(1)}
    if prompt.strip():
        res=buscar_youtube(prompt)
        if res: return {"text":f"{len(res)} videos","videos":res}
    return {"text":"Escribí que buscar"}

# ---------- Clima (con errores visibles en los logs de Render) ----------
def obtener_clima(prompt_usuario):
    if not any(k in prompt_usuario.lower() for k in ("clima","temperatura","lluvia")): return None
    try:
        url="https://api.open-meteo.com/v1/forecast?latitude=-26.18&longitude=-58.17&current=temperature_2m,weather_code&timezone=auto"
        r=requests.get(url,timeout=6, headers=UA); r.raise_for_status()
        cur=(r.json() or {}).get("current") or {}
        if "temperature_2m" in cur:
            return f"Clima actual en Formosa: {cur['temperature_2m']}°C."
        print("Clima: respuesta sin temperature_2m:", str(cur)[:200])
    except Exception as ex:
        print("Fallo clima:", ex)
    return "Clima: el servicio no respondió ahora, decile al usuario que lo intente de nuevo en un momento."

def obtener_wikipedia(p):
    if not p.lower().startswith(("que es ","qué es ","wikipedia ")): return None
    try:
        tema=p.split(" ",2)[-1]; r=requests.get("https://es.wikipedia.org/api/rest_v1/page/summary/"+requests.utils.quote(tema),timeout=6, headers=UA)
        ex=(r.json() or {}).get("extract","")[:800]
        if ex: return f"Wikipedia: {ex}"
    except Exception as ex:
        print("Fallo wikipedia:", ex)
    return None
def obtener_cotizaciones(p):
    if "dolar" not in p.lower() and "dólar" not in p.lower(): return None
    try:
        r=requests.get("https://dolarapi.com/v1/dolares",timeout=6, headers=UA); r.raise_for_status(); items=r.json()[:4]
        return "Dólar: "+" | ".join([f"{i['nombre']}: ${i['venta']}" for i in items])
    except Exception as ex:
        print("Fallo dólar:", ex)
        return "Dólar: el servicio no respondió ahora."

SECRET=os.environ.get("NOVA_SECRET",""); ADMIN=os.environ.get("ADMIN_KEY",""); REVOCADAS=set(x.strip() for x in os.environ.get("REVOKED_KEYS","").split(",") if x.strip()); USOS={}
def _firmar(idk): return hmac.new(SECRET.encode(), idk.encode(), hashlib.sha256).hexdigest()[:20]
def crear_key(nombre): nombre=re.sub(r"[^a-z0-9]","",str(nombre).lower())[:12] or "user"; idk=nombre+"-"+secrets.token_hex(4); return "nova-"+idk+"-"+_firmar(idk)
def key_valida(k):
    if not SECRET or not k or not k.startswith("nova-"): return None
    partes=k[5:].split("-");
    if len(partes)!=3: return None
    idk=partes[0]+"-"+partes[1]
    if not hmac.compare_digest(partes[2].encode(), _firmar(idk).encode()): return None
    return None if idk in REVOCADAS else idk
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

HTML = r"""
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1, interactive-widget=resizes-content"><title>Nova V32</title>
<style>
body{background:#0f1115;color:#e2e8f0;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;padding:12px;background:#181b22;border-bottom:1px solid #2a3441;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:8px;padding:8px;background:#181b22;border-bottom:1px solid #2a3441;flex-wrap:wrap;align-items:center}
.tool-btn{background:#1a212b;border:1px solid #2a3441;color:#e2e8f0;padding:8px 16px;border-radius:20px;cursor:pointer}
.chat{padding:10px;padding-bottom:140px}
.msg{max-width:96%;padding:10px 14px 22px 14px;border-radius:16px;margin:8px 0;white-space:pre-wrap;word-wrap:break-word;position:relative}
.user{background:#1e293b;margin-left:auto;border:1px solid #334155}
.bot{background:#1a212b;border:1px solid #2a3441}
.time{position:absolute;bottom:4px;right:10px;font-size:11px;color:#94a3b8}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#181b22;border-top:1px solid #2a3441;align-items:center}
input[type=text]{flex:1;min-width:0;background:#1a212b;border:1px solid #2a3441;border-radius:12px;padding:10px;color:#e2e8f0}
#reactorWrap{display:flex;justify-content:center;padding:6px 0;background:#0f1115}
#reactor{width:120px;height:120px}
.mic-on{background:#ef4444!important}
.video-wrap{width:100%;aspect-ratio:16/9;background:#0f1115;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe{width:100%;height:100%;border:none}
.netflix-card{position:relative;width:100%;height:230px;border-radius:16px;overflow:hidden;cursor:pointer;margin-bottom:12px;border:1px solid #2a3441}
.netflix-card img{width:100%;height:100%;object-fit:cover}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#0f1115;z-index:9999;overflow-y:auto}
.cine-top{height:80px;background:#181b22;display:flex;align-items:center;justify-content:center}
.bulb-btn{width:70px;height:70px;background:#1a212b;border:3px solid #2a3441;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;cursor:pointer}
#juegoOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#0f1115;z-index:9999;flex-direction:column}
.juego-top{display:flex;gap:8px;padding:8px;background:#181b22;border-bottom:1px solid #2a3441;align-items:center;flex-wrap:wrap}
.juego-top select{background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:8px}
#juegoInfo{padding:20px;text-align:center;color:#94a3b8;line-height:1.5}
#juegoCont{flex:1;min-height:0;position:relative;background:#000}
</style></head><body>
<div class="header"><b>NOVA V32</b><button style="background:#3b82f6;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);localStorage.setItem('novamodo','chat');location.reload()">Borrar</button></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button><button class="tool-btn" onclick="location.href='/juego'">Juegos</button><select id="vozSelect" style="background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:6px;max-width:130px"></select></div>
<div id="reactorWrap"><canvas id="reactor" width="240" height="240"></canvas></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay"><div class="cine-top"><div class="bulb-btn" id="bulbBtn" onclick="prenderYSalir()">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div><div class="cine-info"><div class="cine-title" id="cineTitle">video</div></div></div>
<div id="juegoOverlay"><div class="juego-top"><select id="juegoCore"><option value="segaMD">Sega Genesis</option><option value="arcade">Arcade (pesado)</option></select><input type="file" id="juegoFile" style="display:none" onchange="cargarJuego(this)"><button class="tool-btn" onclick="document.getElementById('juegoFile').click()">📁 Elegir juego</button><button class="tool-btn" onclick="cerrarJuegos()">✖ Cerrar</button></div><div id="juegoInfo">Elegí la consola y cargá el archivo de tu juego.<br>Genesis: .md .bin .gen<br>Arcade: el .zip exacto del juego</div><div id="juegoCont"></div></div>
<div class="bar"><input type="file" id="file" accept="image/*,.wav,.bin" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">📷</button><button id="micBtn" onclick="toggleEscucha()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">🎤</button><button id="vozBtn" onclick="toggleVoz()" style="background:#1a212b;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:1px solid #2a3441">🔊</button><input id="txt" type="text" placeholder="Escribir..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let archivoBase64=null, modo=localStorage.getItem('novamodo')||'chat', historial=[];
try{ historial=JSON.parse(localStorage.getItem('hist')||'[]'); }catch(e){ historial=[]; }
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function limpiarTexto(t){ return String(t||'').replace(/\*\*(.+?)\*\*/g,'$1'); }
function setTool(t){ modo=t; localStorage.setItem('novamodo',t); addMsg('Modo '+t,'bot',null,null,null,null,false); }
async function subirFoto(i){ const f=i.files[0]; if(!f)return; const r=new FileReader(); r.onload=e=>{ archivoBase64=e.target.result; addMsg('Archivo cargado','user',null,null,null); }; r.readAsDataURL(f); i.value=''; }
function openCine(id,title){ document.getElementById('cineTitle').innerText=title||'video'; document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+encodeURIComponent(id)+'?autoplay=1" allowfullscreen></iframe>'; document.getElementById('cinemaOverlay').style.display='block'; }
function prenderYSalir(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; }
function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true){
  ts=ts||Date.now(); const t=limpiarTexto(text);
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=t; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; const fr=document.createElement('iframe'); fr.src='https://www.youtube-nocookie.com/embed/'+encodeURIComponent(videoId); w.appendChild(fr); d.appendChild(w); const b=document.createElement('button'); b.className='tool-btn'; b.innerText='🎬 CINE'; b.onclick=()=>openCine(videoId,t); d.appendChild(b); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; c.innerHTML='<img src="https://img.youtube.com/vi/'+encodeURIComponent(v.id)+'/hqdefault.jpg">'; c.onclick=()=>openCine(v.id,v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.borderRadius='12px'; d.appendChild(im); }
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
  const th=document.createElement('div'); th.className='msg bot'; th.innerHTML='Nova está pensando...'; document.getElementById('chat').appendChild(th); setEstado('pensando');
  try{
    const r=await fetch(e,{method:'POST',headers:headers,body:JSON.stringify({prompt:t,image:archivoBase64,history:modo==='chat'?historial:[]})});
    const data=await r.json(); th.remove(); if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null); setEstado('idle'); if(data.text) hablar(data.text);
    if(modo==='chat' && r.ok && data.text){ historial.push({role:'user',text:t},{role:'model',text:data.text}); historial=historial.slice(-20); localStorage.setItem('hist',JSON.stringify(historial)); }
  }catch(err){ th.remove(); setEstado('idle'); addMsg('Servidor despertando','bot'); }
  archivoBase64=null;
}
// EMULADOR DE JUEGOS (EmulatorJS en la página, ROM como URL blob:)
function abrirJuegos(){
  document.getElementById('juegoOverlay').style.display='flex';
  const info=document.getElementById('juegoInfo');
  info.style.display='block';
  info.innerHTML='Elegí la consola y cargá el archivo de tu juego.<br>Genesis: .md .bin .gen<br>Arcade: el .zip exacto del juego';
  if(window.speechSynthesis) speechSynthesis.cancel();
}
function cerrarJuegos(){
  const hayJuego=!!window._romUrl;
  document.getElementById('juegoOverlay').style.display='none';
  document.getElementById('juegoCont').innerHTML='';
  if(window._romUrl){ URL.revokeObjectURL(window._romUrl); window._romUrl=null; }
  if(hayJuego) location.reload(); // EmulatorJS no se reinicia limpio: recargamos
}
async function cargarJuego(inp){
  const f=inp.files[0]; if(!f) return; inp.value='';
  const core=document.getElementById('juegoCore').value;
  const ext=(f.name.split('.').pop()||'').toLowerCase();
  const info=document.getElementById('juegoInfo');
  const log=[]; const mostrar=()=>{ info.style.display='block'; info.style.fontSize='13px'; info.style.padding='8px'; info.style.textAlign='left'; info.innerText=log.slice(-12).join('\n'); };
  if(window._romUrl){ log.push('Tocá Cerrar y volvé a abrir Juegos para cargar otro.'); mostrar(); return; }
  if(core==='segaMD' && ext==='zip'){ log.push('Para Genesis usá una ROM descomprimida (.md .bin .gen).'); mostrar(); return; }
  if(core==='arcade' && ext!=='zip'){ log.push('Para Arcade cargá el .zip del juego.'); mostrar(); return; }
  try{
    // 1) Diagnóstico de la ROM
    const buf=await f.arrayBuffer(); const u8=new Uint8Array(buf);
    const sega=String.fromCharCode(...u8.slice(0x100,0x104));
    log.push('Archivo: '+f.name+' ('+Math.round(f.size/1024)+' KB)');
    if(core==='segaMD'){
      if(sega==='SEGA'){ log.push('ROM Genesis válida (cabecera SEGA OK).'); }
      else if(u8.length>0x200 && String.fromCharCode(...u8.slice(0x300,0x304))==='SEGA'){ log.push('ROM con 512 bytes extra al inicio (formato .smd). Usá otra copia .md o .bin.'); }
      else { log.push('AVISO: no tiene cabecera SEGA en 0x100. Puede ser .smd entrelazada, de otra consola o estar dañada.'); }
    }
    // 2) Capturar errores en pantalla
    const oe=console.error; console.error=function(){ try{ log.push('ERR: '+Array.from(arguments).map(x=>String(x&&x.message||x)).join(' ').slice(0,150)); mostrar(); }catch(e){} oe.apply(console,arguments); };
    window.addEventListener('error',ev=>{ log.push('ERR: '+(ev.message||'script')+' '+String(ev.filename||'').split('/').pop()); mostrar(); });
    window.addEventListener('unhandledrejection',ev=>{ log.push('ERR: '+String(ev.reason&&ev.reason.message||ev.reason).slice(0,150)); mostrar(); });
    // 3) Verificar que el CDN responde
    try{ const rc=await fetch('https://cdn.emulatorjs.org/stable/data/loader.js',{method:'HEAD'}); log.push('CDN EmulatorJS: '+rc.status); }
    catch(e){ log.push('CDN EmulatorJS: NO RESPONDE (bloqueado o sin conexión)'); mostrar(); return; }
    mostrar();
    // 4) Lanzar emulador con la ROM como Blob con extensión correcta
    const nombre=(f.name.replace(/[^\w .-]/g,'')||('rom.'+ext));
    const blob=new Blob([u8],{type:'application/octet-stream'});
    window._romUrl=URL.createObjectURL(blob);
    document.getElementById('juegoCont').innerHTML='<div id="game" style="position:absolute;top:0;left:0;right:0;bottom:0"></div>';
    window.EJS_player='#game';
    window.EJS_core=core;
    window.EJS_gameUrl=window._romUrl;
    window.EJS_gameName=nombre;
    window.EJS_pathtodata='https://cdn.emulatorjs.org/stable/data/';
    window.EJS_startOnLoaded=true;
    window.EJS_threads=false;
    window.EJS_DEBUG_XX=true;
    window.EJS_onGameStart=()=>{ log.push('Juego iniciado'); mostrar(); setTimeout(()=>{ info.style.display='none'; },1500); };
    const sc=document.createElement('script');
    sc.src='https://cdn.emulatorjs.org/stable/data/loader.js';
    sc.onerror=()=>{ log.push('ERR: no se pudo cargar loader.js'); mostrar(); };
    document.body.appendChild(sc);
    log.push('Cargando emulador...'); mostrar();
  }catch(err){ log.push('ERR: '+(err.message||err)); mostrar(); }
}
// VOZ CON FIX DE MUTE
let estadoNova='idle', voces=[], vozOn=localStorage.getItem('novavoz')!=='0', vozElegida=localStorage.getItem('novavoz_nombre')||'', hablando=false, escuchando=false, reconocedor=null;
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
function setEstado(e){ estadoNova=e; const c=document.getElementById('reactor'); if(c) c.style.opacity = e==='idle'?'0.7':'1'; }
(function(){ const c=document.getElementById('reactor'), g=c.getContext('2d'); let t=0; function dib(){ t+=0.02; const w=c.width,cx=w/2,cy=w/2; const col={idle:'#3b82f6',escuchando:'#22c55e',pensando:'#f59e0b',hablando:'#ef4444'}[estadoNova]||'#3b82f6'; const v={idle:0.5,escuchando:1.5,pensando:3,hablando:2}[estadoNova]||0.5; const pul=1+0.06*Math.sin(t*v*3); g.clearRect(0,0,w,w); g.shadowColor=col; g.shadowBlur=18; g.strokeStyle=col; g.lineWidth=3; for(let i=0;i<3;i++){ const r=(40+i*26)*pul; const ang=t*v*(i%2?-1:1)+i; g.beginPath(); g.arc(cx,cy,r,ang,ang+Math.PI*1.3); g.stroke(); } g.beginPath(); g.arc(cx,cy,18*pul,0,Math.PI*2); g.fillStyle=col; g.globalAlpha=0.85; g.fill(); g.globalAlpha=1; requestAnimationFrame(dib); } dib(); })();
function cargarVoces(){ voces=speechSynthesis.getVoices(); const sel=document.getElementById('vozSelect'); if(!sel) return; sel.innerHTML=''; const es=voces.filter(v=>v.lang.toLowerCase().includes('es')); const lista=es.length?es:voces; lista.forEach(v=>{ const o=document.createElement('option'); o.value=v.name; o.textContent=v.name.replace('Google ','').slice(0,22)+` (${v.lang})`; if(v.name===vozElegida) o.selected=true; sel.appendChild(o); }); if(!vozElegida && lista[0]){ vozElegida=lista[0].name; localStorage.setItem('novavoz_nombre',vozElegida); } }
if(window.speechSynthesis){ speechSynthesis.onvoiceschanged=cargarVoces; setTimeout(cargarVoces,600); }
window._utts=[];
function hablar(textoCompleto){
  if(!vozOn || !window.speechSynthesis) return;
  speechSynthesis.cancel(); hablando=true;
  const limpio=String(textoCompleto)
    .replace(/```[\s\S]*?```/g,' ')
    .replace(/https?:\/\/\S+/g,' ')
    .replace(/[*_`#>]/g,'')
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu,'')
    .replace(/\n+/g,'. ');
  const frases=limpio.match(/[^.!?]+[.!?]+|[^.!?]+$/g)||[limpio];
  let i=0;
  function sig(){
    if(!vozOn || !hablando){ setEstado('idle'); return; }
    if(i>=frases.length){ hablando=false; setEstado('idle'); window._utts=[]; return; }
    const parte=frases[i].trim(); if(!parte){ i++; sig(); return; }
    const u=new SpeechSynthesisUtterance(parte); u.lang='es-AR';
    const vo=voces.find(v=>v.name===vozElegida); if(vo){ u.voice=vo; u.lang=vo.lang; }
    u.onstart=()=>{ if(vozOn) setEstado('hablando'); };
    u.onend=()=>{ i++; sig(); }; u.onerror=()=>{ i++; sig(); };
    window._utts.push(u);
    speechSynthesis.speak(u);
  }
  setTimeout(()=>{ speechSynthesis.resume(); sig(); },150);
}
function toggleVoz(){
  vozOn=!vozOn;
  localStorage.setItem('novavoz',vozOn?'1':'0');
  document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';
  hablando=false;
  if(window.speechSynthesis){ speechSynthesis.cancel(); setTimeout(()=>speechSynthesis.cancel(),80); }
  setEstado('idle');
}
document.getElementById('vozSelect')?.addEventListener('change', e=>{ vozElegida=e.target.value; localStorage.setItem('novavoz_nombre',vozElegida); if(vozOn) hablar("Hola señor, esta es mi nueva voz."); });
function toggleEscucha(){
  if(!SR){ addMsg('Usa Chrome','bot',null,null,null,null,false); return; }
  if(escuchando){ reconocedor.stop(); return; }
  if(window.speechSynthesis) speechSynthesis.cancel();
  const mic=document.getElementById('micBtn'); reconocedor=new SR(); reconocedor.lang='es-AR';
  reconocedor.onstart=()=>{ escuchando=true; setEstado('escuchando'); mic.classList.add('mic-on'); };
  reconocedor.onend=()=>{ escuchando=false; setEstado('idle'); mic.classList.remove('mic-on'); };
  reconocedor.onerror=()=>{ escuchando=false; setEstado('idle'); mic.classList.remove('mic-on'); };
  reconocedor.onresult=e=>{ document.getElementById('txt').value=e.results[0][0].transcript; enviar(); };
  reconocedor.start();
}
// FIX TECLADO: sube la barra de escribir por encima del teclado
(function(){
  const vv=window.visualViewport, bar=document.querySelector('.bar'), txt=document.getElementById('txt');
  if(!vv||!bar) return;
  function ajustar(){ const solape=window.innerHeight-vv.height-vv.offsetTop; bar.style.bottom=Math.max(0,solape)+'px'; }
  vv.addEventListener('resize',()=>{ ajustar(); window.scrollTo(0,document.body.scrollHeight); });
  vv.addEventListener('scroll',ajustar);
  if(txt) txt.addEventListener('focus',()=>{ setTimeout(()=>{ ajustar(); window.scrollTo(0,document.body.scrollHeight); },300); });
})();
document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';
window.onload=()=>{
  if(mensajes.length===0){ addMsg('Hola señor, como esta hoy','bot',null,null,null,null,false); }
  mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?' 📷':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false));
};
</script></body></html>
"""


JUEGO_HTML = r"""
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova Juegos</title>
<style>
body{background:#000;color:#e2e8f0;font-family:sans-serif;margin:0}
.top{position:fixed;top:0;left:0;right:0;height:56px;display:flex;gap:8px;padding:8px;box-sizing:border-box;background:#181b22;border-bottom:1px solid #2a3441;align-items:center;z-index:5}
.top select,.top button,.top a{background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:8px 12px;font-size:14px;text-decoration:none}
#info{position:fixed;top:56px;left:0;right:0;z-index:4;background:rgba(15,17,21,.92);font-size:13px;padding:8px;white-space:pre-wrap;display:block}
#cont{position:fixed;top:56px;left:0;right:0;bottom:0;background:#000}
</style></head><body>
<div class="top"><a href="/">◀ Nova</a><select id="core"><option value="segaMD">Sega Genesis</option><option value="arcade">Arcade</option></select><input type="file" id="f" style="display:none" onchange="cargar(this)"><button onclick="document.getElementById('f').click()">📁 Elegir juego</button></div>
<div id="info">Elegí la consola y cargá tu juego.
Genesis: .md .bin .gen (sin comprimir)
Esta página es liviana a propósito: cerrá otras pestañas antes de jugar.</div>
<div id="cont"></div>
<script>
const info=document.getElementById('info'); const log=[];
function mostrar(){ info.style.display='block'; info.innerText=log.slice(-10).join('\n'); }
console.error=(function(oe){ return function(){ try{ log.push('ERR: '+Array.from(arguments).map(x=>String(x&&x.message||x)).join(' ').slice(0,160)); mostrar(); }catch(e){} oe.apply(console,arguments); }; })(console.error);
window.addEventListener('error',ev=>{ log.push('ERR: '+(ev.message||'script')); mostrar(); });
window.addEventListener('unhandledrejection',ev=>{ log.push('ERR: '+String(ev.reason&&ev.reason.message||ev.reason).slice(0,160)); mostrar(); });
let cargado=false;
async function cargar(inp){
  const f=inp.files[0]; if(!f) return; inp.value='';
  if(cargado){ location.reload(); return; }
  const core=document.getElementById('core').value;
  const ext=(f.name.split('.').pop()||'').toLowerCase();
  log.length=0;
  if(core==='segaMD' && ext==='zip'){ log.push('Para Genesis usá una ROM descomprimida (.md .bin .gen).'); mostrar(); return; }
  if(core==='arcade' && ext!=='zip'){ log.push('Para Arcade cargá el .zip del juego.'); mostrar(); return; }
  log.push('Archivo: '+f.name+' ('+Math.round(f.size/1024)+' KB)');
  const url=URL.createObjectURL(f);
  const nombre=f.name.replace(/[^\w .-]/g,'')||('rom.'+ext);
  document.getElementById('cont').innerHTML='<div id="game" style="width:100%;height:100%"></div>';
  window.EJS_player='#game';
  window.EJS_core=core;
  window.EJS_gameUrl=url;
  window.EJS_gameName=nombre;
  window.EJS_pathtodata='https://cdn.emulatorjs.org/stable/data/';
  window.EJS_startOnLoaded=true;
  window.EJS_threads=false;
  window.EJS_onGameStart=()=>{ info.style.display='none'; };
  const sc=document.createElement('script');
  sc.src='https://cdn.emulatorjs.org/stable/data/loader.js';
  sc.onerror=()=>{ log.push('ERR: no se pudo cargar loader.js'); mostrar(); };
  document.body.appendChild(sc);
  cargado=true; log.push('Cargando emulador...'); mostrar();
}
</script></body></html>
"""

@app.route("/juego")
def juego(): return JUEGO_HTML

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
    if not ADMIN or not SECRET: return jsonify({"error":"Falta ADMIN_KEY"}),500
    if not hmac.compare_digest(request.headers.get("X-Admin-Key","").encode(), ADMIN.encode()): return jsonify({"error":"no autorizado"}),403
    nombre=request.args.get("nombre") or "user"
    k=crear_key(nombre); return jsonify({"key":k})

_client=None
def get_client():
    global _client
    if _client is None: _client=genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=20000))
    return _client

INSTRUCCION=(
    "Eres Nova, seria, precisa. Respuestas cortas, sin LaTeX. "
    "Nunca firmes ni agregues nombres al final de una respuesta. "
    "Solo si te preguntan quién te creó, respondé que fue Yamil. "
    "Cada mensaje puede traer un bloque [DATOS EN TIEMPO REAL] con la hora, el clima, el dólar, notas o cálculos ya consultados por el sistema. "
    "Usá esos datos para responder y NUNCA digas que no tenés acceso a internet ni a datos en tiempo real. "
    "Si un dato indica que el servicio no respondió, decilo brevemente y sugerí reintentar."
)
MODELOS_CHAT=["gemini-3.5-flash-lite","gemini-3.5-flash","gemini-2.5-flash-lite","gemini-2.0-flash"]

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        idk,err=_exigir_clave()
        if err: return err
        d=request.get_json(silent=True) or {}
        p=str(d.get("prompt","")).strip()
        if not p: return jsonify({"text":"Escribí algo"})
        if any(g in p.lower() for g in ("prueba este código","ejecuta este código")):
            if not PERMITIR_CODIGO:
                return jsonify({"text":"La ejecución de código está desactivada en este servidor."})
            return jsonify({"text":resolver_con_sandbox(get_client(), p)})
        extras=[obtener_hora_local()]
        for fn in (lambda: ejecutar_sandbox_seguro(p), lambda: gestionar_notas(p,idk), lambda: obtener_clima(p), lambda: obtener_wikipedia(p), lambda: obtener_cotizaciones(p)):
            info=fn()
            if info: extras.append(info)
        contents=[]
        for h in (d.get("history") or [])[-20:]:
            txt=str(h.get("text",""))[:2000]
            if txt: contents.append({"role":"model" if h.get("role")=="model" else "user","parts":[{"text":txt}]})
        contents.append({"role":"user","parts":[{"text":f"{p}\n\n[DATOS EN TIEMPO REAL, usalos para responder]\n"+"\n".join(extras)}]})
        client=get_client(); texto=None; ultimo=""
        for m in MODELOS_CHAT:
            try:
                cfg=types.GenerateContentConfig(system_instruction=INSTRUCCION, max_output_tokens=1024)
                r=client.models.generate_content(model=m, contents=contents, config=cfg)
                texto=r.text; break
            except Exception as ex: ultimo=str(ex); print(f"Fallo {m}: {ultimo[:200]}")
        if texto is None: return jsonify({"text":f"Error modelos: {ultimo[:300]}"}),500
        if "yamil" not in p.lower():
            texto=re.sub(r"[\s.,;:\-—]*Yamil[\s.!]*$","",texto.strip(),flags=re.IGNORECASE)
        return jsonify({"text":texto})
    except Exception as ex: return jsonify({"text":f"Error: {ex}"}),500

if __name__=="__main__": app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
