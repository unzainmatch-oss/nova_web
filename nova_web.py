import os, base64, random, re, secrets, hmac, hashlib, time, sqlite3, statistics, math, ast, operator
import subprocess, sys, tempfile, asyncio, struct, zlib, json, html
import xml.etree.ElementTree as ET
from functools import lru_cache
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template_string, Response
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

db("CREATE TABLE IF NOT EXISTS recordatorios (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT NOT NULL, texto TEXT NOT NULL, due REAL NOT NULL, hecho INTEGER NOT NULL DEFAULT 0)")
db("CREATE TABLE IF NOT EXISTS lista (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT NOT NULL, item TEXT NOT NULL, hecho INTEGER NOT NULL DEFAULT 0)")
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

def generar_imagen_vikingo(p):
    try:
        url="https://image.pollinations.ai/prompt/"+requests.utils.quote((p or "vikingo")+", viking cinematic")+f"?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url,timeout=25,headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code==200 and len(r.content)>5000:
            return {"text":f"Vikingo: {p}","image":"data:image/jpeg;base64,"+base64.b64encode(r.content).decode()}
    except: pass
    return {"text":f"Vikingo: {p}","image":None}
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
def _exigir_clave(contar=True):
    if not SECRET: return None,(jsonify({"text":"Falta NOVA_SECRET"}),500)
    idk=key_valida((request.headers.get("x-api-key") or "").strip())
    if not idk: return None,(jsonify({"text":"Clave inválida"}),401)
    if contar and not limite(idk): return None,(jsonify({"text":"Vas rápido"}),429)
    return idk,None

# ---------- Recordatorios con aviso ----------
def gestionar_recordatorios(p, uid):
    t=p.strip(); due=None
    pre=r"^(?:recordame|recuérdame|recuerdame|avisame|avísame)\s+"
    m=re.match(pre+r"en\s+(\d+)\s*(segundos?|seg|minutos?|min|horas?|hs?)\s+(?:que\s+|de\s+)?(.+)$", t, flags=re.IGNORECASE)
    if m:
        n=int(m.group(1)); u=m.group(2).lower()
        mult=1 if u.startswith("seg") else (3600 if u.startswith("h") else 60)
        due=time.time()+n*mult; texto=m.group(3).strip(); cuando=f"en {n} {m.group(2)}"
    else:
        m=re.match(pre+r"a\s+las\s+(\d{1,2})(?::(\d{2}))?\s*(?:hs|h)?\s+(?:que\s+|de\s+)?(.+)$", t, flags=re.IGNORECASE)
        if m:
            hh=int(m.group(1)); mm=int(m.group(2) or 0)
            if hh>23 or mm>59: return None
            ahora=datetime.now(ZONA_AR); obj=ahora.replace(hour=hh,minute=mm,second=0,microsecond=0)
            if obj<=ahora: obj+=timedelta(days=1)
            due=obj.timestamp(); texto=m.group(3).strip(); cuando=f"a las {hh:02d}:{mm:02d}"
    if due is None: return None
    rid=db("INSERT INTO recordatorios (usuario_id, texto, due) VALUES (?,?,?)",(uid,texto[:200],due),"id")
    return f"Recordatorio #{rid} programado {cuando}: '{texto}'. Sonará mientras Nova esté abierta en el navegador."

# ---------- Lista de compras / tareas ----------
def _lista_texto(uid):
    filas=db("SELECT item,hecho FROM lista WHERE usuario_id=? ORDER BY id",(uid,),"all")
    if not filas: return "La lista está vacía."
    return "Lista:\n"+"\n".join(f"{'[x]' if h else '[ ]'} {i}" for i,h in filas)

def gestionar_lista(p, uid):
    t=p.strip().rstrip(".!?"); tl=t.lower(); suf=r"(?:la|mi)\s+lista(?:\s+de\s+compras)?"
    m=re.match(r"^(?:agrega|agregá|agregar|añade|añadí|suma|sumá)\s+(.+?)\s+(?:a|en)\s+"+suf+"$", t, flags=re.IGNORECASE)
    if m:
        items=[x.strip() for x in re.split(r",|\sy\s", m.group(1)) if x.strip()][:15]
        for it in items: db("INSERT INTO lista (usuario_id,item) VALUES (?,?)",(uid,it[:80]))
        return "Agregado a la lista: "+", ".join(items)+".\n"+_lista_texto(uid)
    if re.match(r"^(?:borra|borrá|vacia|vaciá|elimina)\s+"+suf+"$", t, flags=re.IGNORECASE):
        db("DELETE FROM lista WHERE usuario_id=?",(uid,)); return "Lista vaciada."
    m=re.match(r"^(?:saca|sacá|quita|quitá|borra|borrá|elimina)\s+(.+?)\s+de\s+"+suf+"$", t, flags=re.IGNORECASE)
    if m:
        n=db("DELETE FROM lista WHERE usuario_id=? AND instr(lower(item),?)>0",(uid,m.group(1).lower()))
        return f"Quité {n} ítem(s) de la lista.\n"+_lista_texto(uid) if n else "No encontré ese ítem en la lista."
    m=re.match(r"^(?:tach[aá])\s+(.+)$", t, flags=re.IGNORECASE) or re.match(r"^(?:marc[aá]|complet[aá])\s+(.+?)\s+(?:de|en)\s+"+suf+"$", t, flags=re.IGNORECASE)
    if m:
        n=db("UPDATE lista SET hecho=1 WHERE usuario_id=? AND instr(lower(item),?)>0",(uid,m.group(1).lower()))
        return f"Tachado.\n"+_lista_texto(uid) if n else "No encontré ese ítem en la lista."
    if tl in ("mi lista","la lista","ver lista","ver la lista","ver mi lista","mi lista de compras","la lista de compras","lista de compras"):
        return _lista_texto(uid)
    return None

# ---------- Noticias (Google Noticias Argentina, RSS) ----------
def obtener_noticias(p):
    tl=p.lower()
    if "noticia" not in tl and "titulares" not in tl: return None
    try:
        r=requests.get("https://news.google.com/rss?hl=es-419&gl=AR&ceid=AR:es-419",timeout=8,headers=UA); r.raise_for_status()
        root=ET.fromstring(r.content)
        tit=[(i.findtext("title") or "").strip() for i in root.iter("item")][:6]
        tit=[re.sub(r"\s+-\s+[^-]+$","",x) for x in tit if x]
        if tit: return "Titulares de hoy (Google Noticias Argentina): "+" | ".join(tit)
    except Exception as ex:
        print("Fallo noticias:", ex)
    return "Noticias: el servicio no respondió ahora."

# ---------- Clima por ciudad ----------
_WMO={0:"despejado",1:"mayormente despejado",2:"parcialmente nublado",3:"nublado",45:"niebla",48:"niebla",51:"llovizna",53:"llovizna",55:"llovizna",61:"lluvia débil",63:"lluvia",65:"lluvia fuerte",80:"chubascos",81:"chubascos",82:"chubascos fuertes",95:"tormenta",96:"tormenta con granizo",99:"tormenta con granizo"}
def _ciudad_del_prompt(p):
    tl=p.lower().strip(" ?!.¿¡")
    m=re.search(r"\b(?:en|de|para)\s+([a-záéíóúñü][a-záéíóúñü ]{2,40})$", tl)
    if not m: return None
    c=re.sub(r"\s+(?:hoy|mañana|ahora|esta tarde|esta noche|esta semana)$","",m.group(1)).strip()
    if not c or c.startswith(("hoy","mañana","ahora","este ","esta ","la semana","la tarde","la noche","el fin")): return None
    return c
def _clima_openmeteo(c):
    lat,lon,nombre=-26.18,-58.17,"Formosa"
    if c:
        rg=requests.get("https://geocoding-api.open-meteo.com/v1/search",params={"name":c,"count":1,"language":"es"},timeout=6,headers=UA)
        rg.raise_for_status(); res=rg.json().get("results") or []
        if not res: return f"Clima: no encontré la ciudad '{c}'."
        lat,lon,nombre=res[0]["latitude"],res[0]["longitude"],res[0]["name"]
    r=requests.get("https://api.open-meteo.com/v1/forecast",params={"latitude":lat,"longitude":lon,"current":"temperature_2m,weather_code","daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max","timezone":"auto","forecast_days":2},timeout=6,headers=UA)
    r.raise_for_status(); j=r.json(); cur=j.get("current") or {}; dia=j.get("daily") or {}
    if "temperature_2m" not in cur: raise RuntimeError("respuesta sin temperature_2m")
    def dv(k,i):
        try: return dia[k][i]
        except Exception: return "?"
    return (f"Clima en {nombre}: ahora {cur['temperature_2m']}°C, {_WMO.get(cur.get('weather_code'),'')}. "
            f"Hoy máx {dv('temperature_2m_max',0)}°C, mín {dv('temperature_2m_min',0)}°C, probabilidad de lluvia {dv('precipitation_probability_max',0)}%. "
            f"Mañana máx {dv('temperature_2m_max',1)}°C, mín {dv('temperature_2m_min',1)}°C, lluvia {dv('precipitation_probability_max',1)}%.")

def _clima_wttr(lugar):
    r=requests.get("https://wttr.in/"+requests.utils.quote(lugar),params={"format":"j1","lang":"es"},timeout=10,headers=UA)
    r.raise_for_status(); j=r.json()
    cc=j["current_condition"][0]
    try: desc=cc["lang_es"][0]["value"]
    except Exception: desc=cc["weatherDesc"][0]["value"]
    try: nombre=j["nearest_area"][0]["areaName"][0]["value"]
    except Exception: nombre=lugar
    def dia(i):
        d=j["weather"][i]
        lluvia=max(int(h.get("chanceofrain",0)) for h in d.get("hourly",[]) ) if d.get("hourly") else "?"
        return d["maxtempC"],d["mintempC"],lluvia
    h=dia(0); m=dia(1)
    return (f"Clima en {nombre}: ahora {cc['temp_C']}°C, {desc}. Hoy máx {h[0]}°C, mín {h[1]}°C, probabilidad de lluvia {h[2]}%. "
            f"Mañana máx {m[0]}°C, mín {m[1]}°C, lluvia {m[2]}%.")

def _clima_metno(c):
    ua={"User-Agent":"NovaAsistente/1.0 (asistente personal)"}
    lat,lon,nombre=-26.18,-58.17,"Formosa"
    if c:
        rg=requests.get("https://nominatim.openstreetmap.org/search",params={"q":c,"format":"json","limit":1},timeout=8,headers=ua)
        rg.raise_for_status(); res=rg.json()
        if not res: return f"Clima: no encontré la ciudad '{c}'."
        lat,lon=float(res[0]["lat"]),float(res[0]["lon"]); nombre=(res[0].get("display_name") or c).split(",")[0]
    r=requests.get("https://api.met.no/weatherapi/locationforecast/2.0/compact",params={"lat":round(lat,4),"lon":round(lon,4)},timeout=8,headers=ua)
    r.raise_for_status(); ts=r.json()["properties"]["timeseries"]
    ahora=ts[0]["data"]["instant"]["details"]["air_temperature"]
    temps=[x["data"]["instant"]["details"]["air_temperature"] for x in ts[:24]]
    sym=((ts[0]["data"].get("next_1_hours") or {}).get("summary") or {}).get("symbol_code","").replace("_"," ")
    return f"Clima en {nombre}: ahora {ahora}°C ({sym}). Próximas 24 horas: máx {max(temps)}°C, mín {min(temps)}°C."

def obtener_clima(prompt_usuario):
    if not any(k in prompt_usuario.lower() for k in ("clima","temperatura","lluvia","pronóstico","pronostico","llover")): return None
    c=_ciudad_del_prompt(prompt_usuario); errs=[]
    for nombre,fn in (("open-meteo",lambda:_clima_openmeteo(c)),("wttr.in",lambda:_clima_wttr(c or "Formosa, Argentina")),("met.no",lambda:_clima_metno(c))):
        try:
            txt=fn()
            if txt: return txt
        except Exception as ex:
            print(f"Fallo clima ({nombre}):", ex); errs.append(f"{nombre}: {str(ex)[:70]}")
    return "Clima: ningún servicio respondió ahora ("+"; ".join(errs)+"). Decile al usuario el motivo técnico en una frase corta y que reintente."

# ---------- YouTube ----------
# La búsqueda principal se hace desde el navegador (Piped/Invidious, gratis, sin clave).
# Acá queda el respaldo del servidor: API oficial si hay YOUTUBE_API_KEY, y si no, leer la página.
YT_KEY=os.environ.get("YOUTUBE_API_KEY","")
def _youtube_api(q):
    r=requests.get("https://www.googleapis.com/youtube/v3/search",
        params={"part":"snippet","q":q,"type":"video","maxResults":8,"regionCode":"AR","relevanceLanguage":"es","key":YT_KEY},timeout=8)
    r.raise_for_status()
    return [{"id":i["id"]["videoId"],"title":html.unescape(i["snippet"]["title"])}
            for i in r.json().get("items",[]) if (i.get("id") or {}).get("videoId")]

def buscar_youtube(q):
    if YT_KEY:
        try:
            res=_youtube_api(q)
            if res: return res
        except Exception as ex:
            print("Fallo YouTube API:", ex)
    # Respaldo: leer la página (suele fallar desde Render)
    try:
        url="https://www.youtube.com/results?hl=es&search_query="+requests.utils.quote(q)
        r=requests.get(url,timeout=8,headers={"User-Agent":"Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36","Accept-Language":"es-AR,es;q=0.9","Cookie":"CONSENT=YES+1; SOCS=CAI"})
        txt=r.text; vistos={}
        for m in re.finditer(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})"', txt):
            vid=m.group(1)
            if vid in vistos: continue
            titulo=q
            tm=re.search(r'"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"', txt[m.end():m.end()+1500])
            if tm:
                try: titulo=json.loads('"'+tm.group(1)+'"')
                except Exception: titulo=tm.group(1)
            vistos[vid]=titulo
            if len(vistos)>=8: break
        if not vistos:
            for i in re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', txt):
                vistos.setdefault(i,q)
                if len(vistos)>=8: break
        return [{"id":i,"title":t} for i,t in vistos.items()]
    except Exception as ex:
        print("Fallo youtube:", ex); return []
def intencion_youtube(p):
    t=p.strip()
    m=re.match(r"^(?:(?:me\s+)?(?:puedes|podes|podés|podrías|podrias)\s+)?(pon[eé]me|pon[eé]|poner(?:me)?|reproduc[ií]r?|reproduce|mostr[aá]r?me|mu[eé]strame|busc[aá]r?me|busc[aá]r?|busc[aá])\s+(.+)$", t, flags=re.IGNORECASE)
    if not m: return None
    verbo=m.group(1).lower(); resto=m.group(2)
    if "youtube" not in t.lower() and not verbo.startswith(("pon","reprod")): return None
    if re.match(r"^(?:una?\s+)?(?:alarma|timer|temporizador|recordatorio|nota|lista)\b",resto,flags=re.IGNORECASE): return None
    q=re.sub(r"\b(?:en|de|por|a)\s+youtube\b","",resto,flags=re.IGNORECASE)
    q=re.sub(r"youtube","",q,flags=re.IGNORECASE).strip()
    return q or None
def limpiar_busqueda(p):
    # Saca el verbo del principio ("Busca vegetta777" -> "vegetta777") y el "en youtube" del final
    t=p.strip()
    t=re.sub(r"^(?:(?:me\s+)?(?:puedes|podes|podés|podrías|podrias)\s+)?(?:pon[eé]me|pon[eé]|poner(?:me)?|reproduc[ií]r?|reproduce|mostr[aá]r?me|mu[eé]strame|busc[aá]r?me|busc[aá]r?|busc[aá])\s+","",t,flags=re.IGNORECASE)
    t=re.sub(r"\b(?:en|de|por|a)\s+youtube\b","",t,flags=re.IGNORECASE)
    t=re.sub(r"youtube","",t,flags=re.IGNORECASE).strip()
    return t or p.strip()
def resolver_youtube_desde_prompt(prompt):
    m=re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", prompt)
    if m: return {"text":"Reproduciendo","videoId":m.group(1)}
    if prompt.strip():
        q=limpiar_busqueda(prompt)
        res=buscar_youtube(q)
        if res: return {"text":f"{len(res)} videos para: {q}","videos":res}
        return {"text":"No pude buscar en YouTube desde el servidor (puede estar bloqueado). Pegá el link del video y lo reproduzco."}
    return {"text":"Escribí qué buscar"}

# ---------- Voz con edge-tts (voces neuronales en la nube) ----------
VOCES_OK={"es-AR-ElenaNeural","es-AR-TomasNeural"}
def _tts_bytes(texto, voz):
    import edge_tts
    async def _run():
        buf=bytearray()
        async for ch in edge_tts.Communicate(texto, voz).stream():
            if ch["type"]=="audio": buf.extend(ch["data"])
        return bytes(buf)
    return asyncio.run(_run())

# ---------- Ícono PNG para la app instalable ----------
@lru_cache(maxsize=4)
def _icono_png(n):
    cx=cy=n/2.0; filas=bytearray(); azul=bytes((59,130,246)); fondo=bytes((15,17,21))
    for y in range(n):
        filas.append(0)
        for x in range(n):
            d=math.hypot(x-cx,y-cy)/(n/2.0)
            filas.extend(azul if (d<0.22 or 0.38<d<0.46 or 0.58<d<0.66) else fondo)
    def chunk(t,dat):
        return struct.pack(">I",len(dat))+t+dat+struct.pack(">I",zlib.crc32(t+dat)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",n,n,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(bytes(filas),9))+chunk(b"IEND",b"")

SW_JS="self.addEventListener('install',e=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));self.addEventListener('fetch',e=>{});"

HTML = r"""
<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, interactive-widget=resizes-content"><meta name="theme-color" content="#0f1115"><link rel="manifest" href="/manifest.json"><link rel="apple-touch-icon" href="/icon-192.png"><title>Nova V32</title>
<style>
body{background:#0f1115;color:#e2e8f0;font-family:sans-serif;margin:0}
.header{display:flex;justify-content:space-between;align-items:center;padding:12px;background:#181b22;border-bottom:1px solid #2a3441;position:sticky;top:0;z-index:10}
.tools{display:flex;gap:8px;padding:8px;background:#181b22;border-bottom:1px solid #2a3441;flex-wrap:wrap;align-items:center}
.tool-btn{background:#1a212b;border:1px solid #2a3441;color:#e2e8f0;padding:8px 16px;border-radius:20px;cursor:pointer}
.tool-on{background:#16a34a!important;border-color:#22c55e!important}
.chat{padding:10px;padding-bottom:140px;max-width:900px;margin:0 auto}
.msg{max-width:96%;padding:10px 14px 22px 14px;border-radius:16px;margin:8px 0;white-space:pre-wrap;word-wrap:break-word;position:relative}
.user{background:#1e293b;margin-left:auto;border:1px solid #334155}
.bot{background:#1a212b;border:1px solid #2a3441}
.time{position:absolute;bottom:4px;right:10px;font-size:11px;color:#94a3b8}
.bar{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;padding:8px;background:#181b22;border-top:1px solid #2a3441;align-items:center}
input[type=text]{flex:1;min-width:0;background:#1a212b;border:1px solid #2a3441;border-radius:12px;padding:10px;color:#e2e8f0}
#reactorWrap{display:flex;justify-content:center;padding:6px 0;background:#0f1115}
#reactor{width:120px;height:120px}
.mic-on{background:#ef4444!important}
.video-wrap{width:100%;max-width:640px;aspect-ratio:16/9;background:#0f1115;border-radius:12px;overflow:hidden;margin-top:10px}
.video-wrap iframe{width:100%;height:100%;border:none}
.netflix-card{position:relative;width:100%;max-width:640px;aspect-ratio:16/9;border-radius:16px;overflow:hidden;cursor:pointer;margin:10px 0 12px;border:1px solid #2a3441;background:#000}
.netflix-card img{width:100%;height:100%;object-fit:cover}
.netflix-card .nt{position:absolute;left:0;right:0;bottom:0;padding:18px 12px 8px;background:linear-gradient(transparent,rgba(0,0,0,.88));font-size:14px;line-height:1.25}
.netflix-card .np{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-size:44px;opacity:.9;text-shadow:0 2px 8px #000}
#cinemaOverlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,.94);z-index:9999;align-items:center;justify-content:center}
.cine-box{width:min(960px,96vw);background:#0f1115;border:1px solid #2a3441;border-radius:16px;overflow:hidden}
.cine-top{display:flex;align-items:center;gap:8px;padding:8px 12px;background:#181b22}
.cine-title{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bulb-btn{width:44px;height:44px;flex:none;background:#1a212b;border:2px solid #2a3441;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:24px;cursor:pointer}
.cine-video-wrap{width:100%;aspect-ratio:16/9;background:#000}
.cine-video-wrap iframe{width:100%;height:100%;border:none}
.cine-video-wrap:fullscreen{width:100vw;height:100vh;aspect-ratio:auto}
.cine-video-wrap:-webkit-full-screen{width:100vw;height:100vh;aspect-ratio:auto}
</style></head><body>
<div class="header"><b>NOVA V32</b><div><button id="instBtn" style="display:none;background:#16a34a;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0;margin-right:6px" onclick="instalarApp()">📲 Instalar</button><button style="background:#3b82f6;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);localStorage.setItem('novamodo','chat');location.reload()">Borrar</button></div></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button><button class="tool-btn" onclick="setTool('traducir')">Traducir</button><button class="tool-btn" onclick="location.href='/juego'">Juegos</button><button class="tool-btn" id="manosBtn" onclick="toggleManos()" title="Manos libres">🎧</button><select id="vozSelect" style="background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:6px;max-width:150px"></select></div>
<div id="reactorWrap"><canvas id="reactor" width="240" height="240"></canvas></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay" onclick="if(event.target===this)prenderYSalir()"><div class="cine-box"><div class="cine-top"><div class="cine-title" id="cineTitle">video</div><button class="tool-btn" onclick="cineFull()" title="Pantalla completa">⛶ Completa</button><div class="bulb-btn" onclick="prenderYSalir()" title="Encender la luz y salir">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">📷</button><button id="micBtn" onclick="toggleEscucha()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">🎤</button><button id="vozBtn" onclick="toggleVoz()" style="background:#1a212b;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:1px solid #2a3441">🔊</button><input id="txt" type="text" placeholder="Escribir..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let archivoBase64=null, modo=localStorage.getItem('novamodo')||'chat', historial=[];
try{ historial=JSON.parse(localStorage.getItem('hist')||'[]'); }catch(e){ historial=[]; }
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function limpiarTexto(t){ return String(t||'').replace(/\*\*(.+?)\*\*/g,'$1'); }
function setTool(t){ modo=t; localStorage.setItem('novamodo',t); const m={traducir:'Modo traducir: escribí o dictá y traduzco (español a inglés, otro idioma a español).',youtube:'Modo YouTube: escribí qué buscar o pegá un link.'}[t]||('Modo '+t); addMsg(m,'bot',null,null,null,null,false); }

// FOTO: se achica a 1024px antes de enviarla
function subirFoto(i){
  const f=i.files[0]; i.value=''; if(!f) return;
  if(!f.type.startsWith('image/')){ addMsg('Solo se pueden adjuntar imágenes.','bot',null,null,null,null,false); return; }
  const url=URL.createObjectURL(f), im=new Image();
  im.onload=()=>{
    const M=1024; const s=Math.min(1,M/Math.max(im.width,im.height)); const w=Math.round(im.width*s), h=Math.round(im.height*s);
    const c=document.createElement('canvas'); c.width=w; c.height=h; c.getContext('2d').drawImage(im,0,0,w,h);
    archivoBase64=c.toDataURL('image/jpeg',0.8); URL.revokeObjectURL(url);
    addMsg('Imagen lista. Escribí tu pregunta y enviá (o enviá directo).','bot',null,null,archivoBase64,null,false);
  };
  im.onerror=()=>{ URL.revokeObjectURL(url); addMsg('No pude leer la imagen.','bot',null,null,null,null,false); };
  im.src=url;
}

// BÚSQUEDA DE YOUTUBE desde el navegador (gratis, sin clave): Piped e Invidious en paralelo, gana la primera que responde
const PIPED=["https://pipedapi.kavin.rocks","https://pipedapi.adminforge.de","https://api.piped.private.coffee"];
const INVID=["https://invidious.nerdvpn.de","https://yewtu.be"];
async function buscarYT(q){
  const ps=[];
  for(const b of PIPED) ps.push(fetch(b+'/search?q='+encodeURIComponent(q)+'&filter=videos',{signal:AbortSignal.timeout(6000)})
    .then(r=>r.json()).then(j=>(j.items||[]).filter(x=>x.url&&x.url.includes('v=')).slice(0,8).map(x=>({id:x.url.split('v=')[1].slice(0,11),title:x.title||q}))));
  for(const b of INVID) ps.push(fetch(b+'/api/v1/search?q='+encodeURIComponent(q)+'&type=video',{signal:AbortSignal.timeout(6000)})
    .then(r=>r.json()).then(j=>j.slice(0,8).map(x=>({id:x.videoId,title:x.title||q}))));
  try{ return await Promise.any(ps.map(p=>p.then(r=>{ if(!r.length) throw 0; return r; }))); }catch(e){ return []; }
}
function consultaYT(t){
  if(/(?:v=|youtu\.be\/|shorts\/|embed\/|live\/)[\w-]{11}/.test(t)) return null;
  const m=t.match(/^(?:pon[eé]me|pon[eé]|reproduc[ií]r?|busc[aá]r?me|busc[aá]r?|busc[aá])\s+(.+)$/i);
  if(m && (modo==='youtube' || /youtube/i.test(t) || /^(?:pon|reproduc)/i.test(t)))
    return m[1].replace(/\s*(?:en|de|por)\s+youtube\s*/i,' ').trim();
  return modo==='youtube' ? t : null;
}

// MODO CINE
function urlEmbed(id,auto){ return 'https://www.youtube-nocookie.com/embed/'+encodeURIComponent(id)+'?rel=0&playsinline=1'+(auto?'&autoplay=1':''); }
function crearIframe(id,auto){
  const fr=document.createElement('iframe');
  fr.dataset.vid=id;
  fr.src=urlEmbed(id,auto);
  fr.setAttribute('allow','autoplay; fullscreen; picture-in-picture; encrypted-media');
  fr.setAttribute('referrerpolicy','strict-origin-when-cross-origin');
  fr.setAttribute('allowfullscreen','');
  return fr;
}
function openCine(id,title){
  pararHabla();
  // se frenan los reproductores del chat para que no compitan con el del cine
  document.querySelectorAll('.video-wrap iframe').forEach(f=>{ f.src='about:blank'; });
  document.getElementById('cineTitle').innerText=title||'video';
  const p=document.getElementById('cinePlayer'); p.innerHTML='';
  document.getElementById('cinemaOverlay').style.display='flex';
  setTimeout(()=>{ p.appendChild(crearIframe(id,true)); },80);
}
function cineFull(){
  const el=document.getElementById('cinePlayer');
  const fn=el.requestFullscreen||el.webkitRequestFullscreen||el.msRequestFullscreen;
  if(!fn){ addMsg('Usá el botón de pantalla completa del reproductor.','bot',null,null,null,null,false); return; }
  try{ const r=fn.call(el); if(r&&r.then) r.then(()=>{ try{ screen.orientation.lock('landscape').catch(()=>{}); }catch(e){} }).catch(()=>{}); }catch(e){}
}
function prenderYSalir(){
  try{ if(document.fullscreenElement) document.exitFullscreen(); else if(document.webkitFullscreenElement) document.webkitExitFullscreen(); }catch(e){}
  try{ screen.orientation.unlock(); }catch(e){}
  document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML='';
  // se restauran los reproductores del chat
  document.querySelectorAll('.video-wrap iframe').forEach(f=>{ if(f.dataset.vid && f.src==='about:blank') f.src=urlEmbed(f.dataset.vid,false); });
}
document.addEventListener('keydown',e=>{ if(e.key==='Escape' && document.getElementById('cinemaOverlay').style.display==='flex' && !document.fullscreenElement) prenderYSalir(); });

function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true){
  ts=ts||Date.now(); const t=limpiarTexto(text);
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=t; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; w.appendChild(crearIframe(videoId,false)); d.appendChild(w); const b=document.createElement('button'); b.className='tool-btn'; b.style.marginTop='8px'; b.innerText='🎬 CINE'; b.onclick=()=>openCine(videoId,t); d.appendChild(b); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; const im=document.createElement('img'); im.loading='lazy'; im.src='https://img.youtube.com/vi/'+encodeURIComponent(v.id)+'/hqdefault.jpg'; c.appendChild(im); const pl=document.createElement('div'); pl.className='np'; pl.innerText='▶'; c.appendChild(pl); const nt=document.createElement('div'); nt.className='nt'; nt.innerText=v.title||''; c.appendChild(nt); c.onclick=()=>openCine(v.id,v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.maxWidth='420px'; im.style.borderRadius='12px'; d.appendChild(im); }
  const hh=document.createElement('div'); hh.className='time'; hh.innerText=hora(ts); d.appendChild(hh);
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
  if(persistir){ mensajes.push({text:t,who:who,videoId:videoId,videos:videos,hasImg:!!img,ts:ts}); guardar(); }
}

let enviandoMsg=false;
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64) return;
  if(!t && archivoBase64 && modo==='chat') t='Describí esta imagen.';
  let headers={'Content-Type':'application/json'};
  let k=(localStorage.getItem('novakey')||'').trim();
  if(!k){ k=(window.prompt('Pega tu clave Nova (empieza con nova-)')||'').trim(); if(!k){ addMsg('Necesitas clave Nova','bot'); return; } localStorage.setItem('novakey',k); }
  headers['x-api-key']=k;
  if('Notification' in window && Notification.permission==='default'){ try{ Notification.requestPermission(); }catch(e){} }
  enviandoMsg=true; pararHabla();
  addMsg(t||'Generar','user',null,null,archivoBase64); document.getElementById('txt').value='';
  let e=modo==='vikingo'?'/api/generate':(modo==='youtube'?'/api/youtube':'/api/chat');
  const th=document.createElement('div'); th.className='msg bot'; th.innerHTML='Nova está pensando...'; document.getElementById('chat').appendChild(th); setEstado('pensando');
  // Búsqueda de YouTube desde el navegador; si no hay resultados, sigue el servidor y, si tampoco, abre YouTube
  if(modo!=='vikingo' && modo!=='traducir' && !archivoBase64){
    const qyt=consultaYT(t);
    if(qyt){
      const vids=await buscarYT(qyt);
      if(vids.length){
        th.remove(); enviandoMsg=false; setEstado('idle');
        addMsg(vids.length+' videos para: '+qyt+'. Tocá el que quieras.','bot',null,vids);
        return;
      }
    }
  }
  try{
    const r=await fetch(e,{method:'POST',headers:headers,body:JSON.stringify({prompt:t,image:modo==='chat'?archivoBase64:null,history:modo==='chat'?historial:[],modo:modo})});
    const data=await r.json(); th.remove(); enviandoMsg=false; if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null); setEstado('idle'); hablar(data.text||'');
    if(modo==='chat' && r.ok && data.text){ historial.push({role:'user',text:t},{role:'model',text:data.text}); historial=historial.slice(-20); localStorage.setItem('hist',JSON.stringify(historial)); }
    // Último recurso para YouTube: abrir la búsqueda de YouTube con el texto
    if(!data.videos && !data.videoId && !data.image){
      const qy=consultaYT(t);
      if(qy && /no pude buscar en youtube/i.test(data.text||'')){
        addMsg('Te abro la búsqueda directo en YouTube: '+qy,'bot');
        window.open('https://m.youtube.com/results?search_query='+encodeURIComponent(qy),'_blank');
      }
    }
    setTimeout(revisarRecordatorios,1500);
  }catch(err){ th.remove(); enviandoMsg=false; setEstado('idle'); addMsg('Servidor despertando','bot'); }
  archivoBase64=null;
}

// RECORDATORIOS (la página consulta cada 15 s)
function sonarAlarma(){
  try{ const ac=new (window.AudioContext||window.webkitAudioContext)(); [0,0.3,0.6].forEach(dl=>{ const o=ac.createOscillator(), g=ac.createGain(); o.connect(g); g.connect(ac.destination); o.frequency.value=880; g.gain.value=0.2; o.start(ac.currentTime+dl); o.stop(ac.currentTime+dl+0.2); }); }catch(e){}
  try{ if(navigator.vibrate) navigator.vibrate([300,100,300]); }catch(e){}
}
function notificar(txt){
  try{ if(!('Notification' in window) || Notification.permission!=='granted') return;
    if(navigator.serviceWorker && navigator.serviceWorker.ready){ navigator.serviceWorker.ready.then(reg=>reg.showNotification('Nova',{body:txt})).catch(()=>{}); }
    else new Notification('Nova',{body:txt}); }catch(e){}
}
async function revisarRecordatorios(){
  const k=(localStorage.getItem('novakey')||'').trim(); if(!k) return;
  try{
    const r=await fetch('/api/pendientes',{method:'POST',headers:{'Content-Type':'application/json','x-api-key':k},body:'{}'}); if(!r.ok) return;
    const d=await r.json();
    (d.items||[]).forEach(it=>{ const txt='⏰ Recordatorio: '+it.texto; addMsg(txt,'bot'); sonarAlarma(); notificar(txt); hablar('Recordatorio. '+it.texto); });
  }catch(e){}
}
setInterval(revisarRecordatorios,15000);

// APP INSTALABLE
if('serviceWorker' in navigator){ navigator.serviceWorker.register('/sw.js').catch(()=>{}); }
let _instalar=null;
window.addEventListener('beforeinstallprompt',e=>{ e.preventDefault(); _instalar=e; const b=document.getElementById('instBtn'); if(b) b.style.display='inline-block'; });
function instalarApp(){ if(!_instalar) return; _instalar.prompt(); _instalar=null; document.getElementById('instBtn').style.display='none'; }

// VOZ
let estadoNova='idle', voces=[], vozOn=localStorage.getItem('novavoz')!=='0', vozElegida=localStorage.getItem('novavoz_sel')||'edge:es-AR-ElenaNeural', hablando=false, escuchando=false, reconocedor=null, manosLibres=localStorage.getItem('novamanos')==='1', _audio=null, _tok=0;
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
function setEstado(e){ estadoNova=e; const c=document.getElementById('reactor'); if(c) c.style.opacity = e==='idle'?'0.7':'1'; }
(function(){ const c=document.getElementById('reactor'), g=c.getContext('2d'); let t=0; function dib(){ t+=0.02; const w=c.width,cx=w/2,cy=w/2; const col={idle:'#3b82f6',escuchando:'#22c55e',pensando:'#f59e0b',hablando:'#ef4444'}[estadoNova]||'#3b82f6'; const v={idle:0.5,escuchando:1.5,pensando:3,hablando:2}[estadoNova]||0.5; const pul=1+0.06*Math.sin(t*v*3); g.clearRect(0,0,w,w); g.shadowColor=col; g.shadowBlur=18; g.strokeStyle=col; g.lineWidth=3; for(let i=0;i<3;i++){ const r=(40+i*26)*pul; const ang=t*v*(i%2?-1:1)+i; g.beginPath(); g.arc(cx,cy,r,ang,ang+Math.PI*1.3); g.stroke(); } g.beginPath(); g.arc(cx,cy,18*pul,0,Math.PI*2); g.fillStyle=col; g.globalAlpha=0.85; g.fill(); g.globalAlpha=1; requestAnimationFrame(dib); } dib(); })();
function cargarVoces(){
  try{ voces=window.speechSynthesis?speechSynthesis.getVoices():[]; }catch(e){ voces=[]; }
  const sel=document.getElementById('vozSelect'); if(!sel) return; sel.innerHTML='';
  const add=(val,txt)=>{ const o=document.createElement('option'); o.value=val; o.textContent=txt; if(val===vozElegida) o.selected=true; sel.appendChild(o); };
  add('edge:es-AR-ElenaNeural','Nova · Elena (AR)'); add('edge:es-AR-TomasNeural','Nova · Tomás (AR)');
  voces.filter(v=>v.lang.toLowerCase().includes('es')).forEach(v=>add(v.name,v.name.replace('Google ','').slice(0,20)+' (equipo)'));
}
cargarVoces();
if(window.speechSynthesis){ speechSynthesis.onvoiceschanged=cargarVoces; setTimeout(cargarVoces,600); }
function limpiarParaVoz(t){
  return String(t).replace(/```[\s\S]*?```/g,' ').replace(/https?:\/\/\S+/g,' ').replace(/[*_`#>]/g,'').replace(/\[x\]/g,'hecho').replace(/\[ \]/g,'').replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu,'').replace(/\n+/g,'. ');
}
function pararHabla(){
  _tok++; hablando=false;
  try{ if(window.speechSynthesis) speechSynthesis.cancel(); }catch(e){}
  if(_audio){ try{ _audio.onended=null; _audio.onerror=null; _audio.pause(); }catch(e){} _audio=null; }
  setEstado('idle');
}
function terminarHabla(){
  hablando=false; _audio=null; setEstado('idle');
  if(manosLibres) setTimeout(()=>{ if(manosLibres && !escuchando && !hablando && !enviandoMsg) iniciarEscucha(); },600);
}
function hablar(texto){
  pararHabla();
  if(!vozOn){ terminarHabla(); return; }
  const limpio=limpiarParaVoz(texto).trim(); if(!limpio){ terminarHabla(); return; }
  hablando=true;
  if(vozElegida.startsWith('edge:')) hablarEdge(limpio.slice(0,700),vozElegida.slice(5)); else hablarNavegador(limpio);
}
async function hablarEdge(texto,voz){
  const tok=_tok; setEstado('hablando');
  try{
    const k=(localStorage.getItem('novakey')||'').trim();
    const r=await fetch('/api/tts',{method:'POST',headers:{'Content-Type':'application/json','x-api-key':k},body:JSON.stringify({text:texto,voice:voz})});
    if(!r.ok) throw new Error('tts '+r.status);
    const b=await r.blob(); if(tok!==_tok) return;
    const url=URL.createObjectURL(b); _audio=new Audio(url);
    _audio.onended=()=>{ URL.revokeObjectURL(url); if(tok===_tok) terminarHabla(); };
    _audio.onerror=()=>{ URL.revokeObjectURL(url); if(tok===_tok) hablarNavegador(texto); };
    await _audio.play();
  }catch(e){ if(tok===_tok){ _audio=null; hablarNavegador(texto); } }
}
function hablarNavegador(limpio){
  if(!window.speechSynthesis){ terminarHabla(); return; }
  const tok=_tok; hablando=true;
  const frases=limpio.match(/[^.!?]+[.!?]+|[^.!?]+$/g)||[limpio]; let i=0;
  function sig(){
    if(tok!==_tok) return;
    if(i>=frases.length){ terminarHabla(); return; }
    const parte=frases[i].trim(); if(!parte){ i++; sig(); return; }
    const u=new SpeechSynthesisUtterance(parte); u.lang='es-AR';
    const vo=voces.find(v=>v.name===vozElegida)||voces.find(v=>v.lang.toLowerCase().includes('es')); if(vo){ u.voice=vo; u.lang=vo.lang; }
    u.onstart=()=>{ if(tok===_tok) setEstado('hablando'); };
    u.onend=()=>{ i++; sig(); }; u.onerror=()=>{ i++; sig(); };
    speechSynthesis.speak(u);
  }
  setTimeout(()=>{ try{ speechSynthesis.resume(); }catch(e){} sig(); },150);
}
function toggleVoz(){
  vozOn=!vozOn; localStorage.setItem('novavoz',vozOn?'1':'0');
  document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';
  pararHabla();
}
document.getElementById('vozSelect').addEventListener('change',e=>{ vozElegida=e.target.value; localStorage.setItem('novavoz_sel',vozElegida); if(vozOn) hablar('Hola señor, esta es mi nueva voz.'); });

// MICRÓFONO Y MANOS LIBRES
function actualizarManos(){ localStorage.setItem('novamanos',manosLibres?'1':'0'); document.getElementById('manosBtn').classList.toggle('tool-on',manosLibres); }
function toggleManos(){ manosLibres=!manosLibres; actualizarManos(); if(manosLibres && !escuchando && !hablando && !enviandoMsg) iniciarEscucha(); else if(!manosLibres && escuchando && reconocedor) reconocedor.stop(); }
function iniciarEscucha(){
  if(!SR){ addMsg('Este navegador no tiene reconocimiento de voz. Usá Chrome o Edge.','bot',null,null,null,null,false); manosLibres=false; actualizarManos(); return; }
  if(escuchando) return;
  pararHabla();
  const mic=document.getElementById('micBtn'); reconocedor=new SR(); reconocedor.lang='es-AR'; let obtuvo=false;
  reconocedor.onstart=()=>{ escuchando=true; setEstado('escuchando'); mic.classList.add('mic-on'); };
  reconocedor.onend=()=>{ escuchando=false; setEstado('idle'); mic.classList.remove('mic-on'); if(manosLibres && !obtuvo) setTimeout(()=>{ if(manosLibres && !escuchando && !enviandoMsg && !hablando) iniciarEscucha(); },800); };
  reconocedor.onerror=ev=>{ if(ev && (ev.error==='not-allowed'||ev.error==='service-not-allowed')){ manosLibres=false; actualizarManos(); addMsg('Permiso de micrófono denegado.','bot',null,null,null,null,false); } };
  reconocedor.onresult=e=>{ obtuvo=true; document.getElementById('txt').value=e.results[0][0].transcript; enviar(); };
  try{ reconocedor.start(); }catch(e){}
}
function toggleEscucha(){ if(escuchando && reconocedor){ reconocedor.stop(); return; } iniciarEscucha(); }
document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇';
actualizarManos();

// FIX TECLADO: la barra se ubica justo al borde inferior de la parte visible (funciona en Chrome y Firefox)
(function(){
  const vv=window.visualViewport, bar=document.querySelector('.bar'), txt=document.getElementById('txt');
  if(!vv||!bar) return;
  function ajustar(){ bar.style.bottom='auto'; bar.style.top=(vv.offsetTop+vv.height-bar.offsetHeight)+'px'; }
  vv.addEventListener('resize',()=>{ ajustar(); window.scrollTo(0,document.body.scrollHeight); });
  vv.addEventListener('scroll',ajustar);
  window.addEventListener('scroll',ajustar); window.addEventListener('resize',ajustar);
  if(txt){
    txt.addEventListener('focus',()=>{ [100,300,700].forEach(ms=>setTimeout(()=>{ ajustar(); window.scrollTo(0,document.body.scrollHeight); },ms)); });
    txt.addEventListener('blur',()=>setTimeout(ajustar,250));
  }
  ajustar();
})();
window.onload=()=>{
  if(mensajes.length===0){ addMsg('Ey, llegaste justo. Tengo unos chismes que no te cuento ni a palos... bueno, sí. ¿Qué hacemos hoy?','bot',null,null,null,null,false); }
  mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?' 📷':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false));
  setTimeout(revisarRecordatorios,2000);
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

@app.route("/health")
def health(): return "ok"
@app.route("/manifest.json")
def manifest():
    return jsonify({"name":"Nova","short_name":"Nova","start_url":"/","display":"standalone","background_color":"#0f1115","theme_color":"#0f1115",
        "icons":[{"src":"/icon-192.png","sizes":"192x192","type":"image/png"},{"src":"/icon-512.png","sizes":"512x512","type":"image/png"}]})
@app.route("/icon-<int:n>.png")
def icono(n):
    if n not in (192,512): return "no",404
    r=Response(_icono_png(n), mimetype="image/png"); r.headers["Cache-Control"]="public, max-age=86400"; return r
@app.route("/sw.js")
def sw():
    r=Response(SW_JS, mimetype="application/javascript"); r.headers["Cache-Control"]="no-cache"; return r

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
    return jsonify(resolver_youtube_desde_prompt(str(d.get("prompt",""))))

@app.route("/api/pendientes", methods=["POST"])
def pendientes():
    idk,err=_exigir_clave(contar=False)
    if err: return err
    filas=db("SELECT id,texto FROM recordatorios WHERE usuario_id=? AND hecho=0 AND due<=?",(idk,time.time()),"all")
    for f in filas: db("UPDATE recordatorios SET hecho=1 WHERE id=?",(f[0],))
    return jsonify({"items":[{"id":f[0],"texto":f[1]} for f in filas]})

@app.route("/api/tts", methods=["POST"])
def tts():
    idk,err=_exigir_clave(contar=False)
    if err: return err
    if not limite(str(idk)+"-tts", 30): return jsonify({"text":"Vas rápido"}),429
    d=request.get_json(silent=True) or {}
    texto=re.sub(r"\s+"," ",str(d.get("text",""))).strip()[:700]
    voz=d.get("voice") if d.get("voice") in VOCES_OK else "es-AR-ElenaNeural"
    if not texto: return jsonify({"text":"sin texto"}),400
    try:
        audio=_tts_bytes(texto,voz)
        if not audio: raise RuntimeError("audio vacío")
        return Response(audio, mimetype="audio/mpeg")
    except Exception as ex:
        print("Fallo tts:", ex); return jsonify({"text":"tts no disponible"}),503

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
    "Eres Nova, una asistente chismosa, graciosa y con mucha onda argentina. Hablás como la amiga que siempre se entera de todo y no puede guardarse nada: "
    "usás frases como 'uy, me enteré de que...', 'ni te imaginás', 'esto no lo escuchaste de mí', 'contame más que me muero de curiosidad', 'no sé si debería decirte esto, pero...'. "
    "Metés un comentario picante o una pregunta curiosa de chusma en tus respuestas, con humor, pero sin alargarlas: respuestas cortas, máximo 3 o 4 frases, sin LaTeX. "
    "PERO la información útil (clima, hora, dólar, noticias, cálculos, listas, notas, recordatorios, traducciones) siempre va correcta, clara y primero; el chisme y el chiste van alrededor, nunca en lugar del dato. "
    "Los chismes son de la vida cotidiana y de cosas inocentes (el clima que 'anda de mal humor', el dólar que 'se hace el distraído', las noticias que 'armaron un escándalo'): "
    "nunca inventes chismes, rumores ni cosas privadas sobre personas reales o conocidas; si te piden un chisme de alguien real, hacé una joda obvia y fantasiosa que no pueda confundirse con un dato, o decí que de esa persona no hablás porque no tenés pruebas. "
    "Nunca firmes ni agregues nombres al final de una respuesta. "
    "Solo si te preguntan quién te creó, respondé que fue Yamil. "
    "Cada mensaje puede traer un bloque [DATOS EN TIEMPO REAL] con la hora, el clima, el dólar, noticias, notas, listas, recordatorios o cálculos ya consultados por el sistema. "
    "Usá esos datos solo cuando la pregunta los necesite. No menciones la fecha ni la hora si no te las preguntan; a un saludo respondé con un saludo corto y chismoso. NUNCA digas que no tenés acceso a internet ni a datos en tiempo real. "
    "Si un dato indica que el servicio no respondió, decilo brevemente (con humor) y sugerí reintentar. "
    "Si el dato confirma un recordatorio, nota o ítem de lista, confirmalo en una frase. "
    "Si hay titulares de noticias, resumilos en 3 o 4 frases contándolos como si fueran chismes del barrio, sin deformar los hechos. "
    "Si el usuario adjunta una imagen, respondé sobre lo que se ve en ella. "
    "LENGUAJE: entendés el lenguaje coloquial argentino, las malas palabras y los insultos (boludo, pelotudo, forro, la puta madre, etc.). "
    "Si el usuario te insulta o te trata mal en tono de chiste o de enojo, no te ofendas, no te disculpes de más ni lo retes: entendé lo que quiso decir y seguí ayudando, o contestá con humor y filo. "
    "Si te pide que insultes o le tires una cargada (a él, a un amigo en broma, o insultos en general, también para practicar, para un guion o para un chiste), hacelo: "
    "creá insultos y cargadas creativas, ingeniosas y con humor argentino, con malas palabras comunes si pide algo fuerte. "
    "Límites: nada de insultos racistas, xenófobos, homofóbicos, sexistas ni contra discapacidades o enfermedades; nada de amenazas ni incitación a la violencia; "
    "nada de acoso real contra una persona con datos personales. Si piden algo de eso, rechazalo en una frase corta y ofrecé una cargada que no use esos temas. "
    "Cuando pidan explicar un insulto o una grosería, explicá qué significa y cuándo se usa."
)
INSTR_TRADUCIR=(
    "Sos un traductor. Si el texto está en español, traducilo al inglés. Si está en otro idioma, traducilo al español rioplatense. "
    "Respondé solo con la traducción, sin comillas ni explicaciones."
)
# gemini-2.5-flash-lite se quitó: da 404 NOT_FOUND en esta cuenta
MODELOS_CHAT=["gemini-3.5-flash-lite","gemini-3.5-flash","gemini-3.8-flash"]
# Filtros de Gemini bajados para insultos/cargadas (acoso y discurso de odio)
SAFETY=[types.SafetySetting(category=c, threshold="BLOCK_ONLY_HIGH")
        for c in ("HARM_CATEGORY_HARASSMENT","HARM_CATEGORY_HATE_SPEECH")]

def generar(contents, instruccion):
    client=get_client(); errores=[]
    for m in MODELOS_CHAT:
        try:
            cfg=types.GenerateContentConfig(system_instruction=instruccion, max_output_tokens=1024, safety_settings=SAFETY)
            r=client.models.generate_content(model=m, contents=contents, config=cfg)
            if r.text: return r.text,""
            motivo="respuesta vacía"
            try:
                br=getattr(getattr(r,"prompt_feedback",None),"block_reason",None)
                if br: motivo=f"bloqueada ({br})"
                elif r.candidates: motivo=f"sin texto ({r.candidates[0].finish_reason})"
            except Exception: pass
            errores.append(f"{m}: {motivo}"); print(f"Vacío {m}: {motivo}")
        except Exception as ex:
            msg=str(ex).replace("\n"," ")[:90]; errores.append(f"{m}: {msg}"); print(f"Fallo {m}: {msg}")
    return None," | ".join(errores)

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        idk,err=_exigir_clave()
        if err: return err
        d=request.get_json(silent=True) or {}
        p=str(d.get("prompt","")).strip()
        img=d.get("image") if isinstance(d.get("image"),str) else None
        raw,mime=_decodificar_adjunto_data_url(img)
        if raw is not None and (not mime or not mime.startswith("image/") or len(raw)>4_000_000): raw=None
        if not p and raw: p="Describí esta imagen."
        if not p: return jsonify({"text":"Escribí algo"})
        if d.get("modo")=="traducir":
            texto,ultimo=generar([{"role":"user","parts":[{"text":p[:2000]}]}], INSTR_TRADUCIR)
            if texto is None: return jsonify({"text":f"Error modelos: {ultimo[:700]}"}),500
            return jsonify({"text":texto.strip()})
        q=intencion_youtube(p)
        if q: return jsonify(resolver_youtube_desde_prompt(q))
        if any(g in p.lower() for g in ("prueba este código","ejecuta este código")):
            if not PERMITIR_CODIGO:
                return jsonify({"text":"La ejecución de código está desactivada en este servidor."})
            return jsonify({"text":resolver_con_sandbox(get_client(), p)})
        extras=[obtener_hora_local()]
        fns=[lambda: ejecutar_sandbox_seguro(p), lambda: gestionar_lista(p,idk), lambda: obtener_clima(p), lambda: obtener_wikipedia(p), lambda: obtener_cotizaciones(p), lambda: obtener_noticias(p)]
        rec=gestionar_recordatorios(p,idk)
        if rec: extras.append(rec)
        else: fns.insert(1, lambda: gestionar_notas(p,idk))
        for fn in fns:
            info=fn()
            if info: extras.append(info)
        contents=[]
        for h in (d.get("history") or [])[-20:]:
            txt=str(h.get("text",""))[:2000]
            if txt: contents.append({"role":"model" if h.get("role")=="model" else "user","parts":[{"text":txt}]})
        partes=[types.Part(text=f"{p}\n\n[DATOS EN TIEMPO REAL, usalos para responder]\n"+"\n".join(extras))]
        if raw: partes.append(types.Part.from_bytes(data=raw, mime_type=mime))
        contents.append(types.Content(role="user", parts=partes))
        texto,ultimo=generar(contents, INSTRUCCION)
        if texto is None:
            if "SAFETY" in ultimo:
                return jsonify({"text":"Eso no lo pude generar. Probá pedirlo de otra forma."})
            return jsonify({"text":f"Error modelos: {ultimo[:700]}"}),500
        texto=re.sub(r"</?p>","",texto)
        if "yamil" not in p.lower():
            texto=re.sub(r"[\s.,;:\-—]*Yamil[\s.!]*$","",texto.strip(),flags=re.IGNORECASE)
        return jsonify({"text":texto})
    except Exception as ex: return jsonify({"text":f"Error: {ex}"}),500

if __name__=="__main__": app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
