import os, base64, random, re, secrets, hmac, hashlib, time, sqlite3, statistics, math, ast, operator
import sys, struct, zlib, json
import xml.etree.ElementTree as ET
from functools import lru_cache
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, Response, abort
import requests
from google import genai
from google.genai import types

app = Flask(__name__)
ZONA_AR = ZoneInfo("America/Argentina/Buenos_Aires")
DB_PATH = os.path.abspath(os.environ.get("NOVA_DB_PATH", "/tmp/nova_notas.db"))
UA = {"User-Agent": "Mozilla/5.0 (compatible; NovaV32/1.0)"}

SECRET=os.environ.get("NOVA_SECRET","")
ADMIN=os.environ.get("ADMIN_KEY","")
if not SECRET:
    raise RuntimeError("Falta NOVA_SECRET - configuralo en Render")

REVOCADAS=set(x.strip() for x in os.environ.get("REVOKED_KEYS","").split(",") if x.strip())
USOS={}
YT_KEY=os.environ.get("YOUTUBE_API_KEY","")
VOCES_OK={"es-AR-ElenaNeural","es-AR-TomasNeural"}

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
            texto=m.group(1).strip()[:500]
            ahora=datetime.now(ZONA_AR).strftime("%d/%m/%Y %H:%M")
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

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv, ast.Pow: operator.pow}
_UNARIOS = {ast.USub: operator.neg, ast.UAdd: operator.pos}
_CONSTANTES = {"pi": math.pi, "e": math.e}
_FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round, "min": min, "max": max, "mean": lambda *a: statistics.mean(a)}

def _eval_nodo(n):
    if isinstance(n, ast.Expression): return _eval_nodo(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool): return n.value
    if isinstance(n, ast.Name) and n.id in _CONSTANTES: return _CONSTANTES[n.id]
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        a = _eval_nodo(n.left); b = _eval_nodo(n.right)
        if isinstance(n.op, ast.Pow) and (abs(b) > 20 or abs(a) > 1e5): raise ValueError("potencia demasiado grande")
        return _OPS[type(n.op)](a, b)
    if isinstance(n, ast.UnaryOp) and type(n.op) in _UNARIOS: return _UNARIOS[type(n.op)](_eval_nodo(n.operand))
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords: return _FUNCS[n.func.id](*[_eval_nodo(x) for x in n.args])
    raise ValueError("expresión no permitida")

def ejecutar_sandbox_seguro(p):
    if not any(k in p.lower() for k in ("calcula","resuelve","formula")): return None
    try:
        expr = p.split(":")[-1] if ":" in p else re.sub(r"^\s*(calcula|resuelve|formula)\w*\s*", "", p, flags=re.IGNORECASE)
        expr = expr.strip().replace("^", "**").replace(",", ".")[:100]
        val = _eval_nodo(ast.parse(expr, mode="eval"))
        return f"Cálculo: {expr} = {val}"
    except Exception: return None

def _decodificar_adjunto_data_url(data_url):
    if not data_url or not data_url.startswith("data:"): return None,None
    try: cab,b64=data_url.split(",",1); mime=cab.split(";")[0].replace("data:",""); raw=base64.b64decode(b64); return raw,mime
    except: return None,None

def generar_imagen_vikingo(p):
    try:
        p = str(p[:200])
        url="https://image.pollinations.ai/prompt/"+requests.utils.quote((p or "vikingo")+", viking cinematic")+f"?width=768&height=1024&seed={random.randint(1,9999999)}&model=flux&nologo=true"
        r=requests.get(url,timeout=15,headers=UA)
        if r.status_code==200 and len(r.content)>5000:
            return {"text":f"Vikingo: {p}","image":"data:image/jpeg;base64,"+base64.b64encode(r.content).decode()}
    except: pass
    return {"text":f"Vikingo: {p}","image":None}

def obtener_wikipedia(p):
    if not p.lower().startswith(("que es ","qué es ","wikipedia ")): return None
    try:
        tema=re.sub(r"^(?:qu[eé] es|wikipedia)\s+","",p.strip(" ?!.¿¡"),flags=re.IGNORECASE)
        r=requests.get("https://es.wikipedia.org/api/rest_v1/page/summary/"+requests.utils.quote(tema),timeout=6, headers=UA)
        ex=(r.json() or {}).get("extract","")[:800]
        if ex: return f"Wikipedia: {ex}"
    except Exception as ex: print("Fallo wikipedia:", ex)
    return None

def obtener_cotizaciones(p):
    if "dolar" not in p.lower() and "dólar" not in p.lower(): return None
    try:
        r=requests.get("https://dolarapi.com/v1/dolares",timeout=6, headers=UA); r.raise_for_status(); items=r.json()[:4]
        return "Dólar: "+" | ".join([f"{i['nombre']}: ${i['venta']}" for i in items])
    except Exception as ex:
        print("Fallo dólar:", ex); return "Dólar: el servicio no respondió ahora."

def _firmar(idk): return hmac.new(SECRET.encode(), idk.encode(), hashlib.sha256).hexdigest()[:20]
def crear_key(nombre): nombre=re.sub(r"[^a-z0-9]","",str(nombre).lower())[:12] or "user"; idk=nombre+"-"+secrets.token_hex(4); return "nova-"+idk+"-"+_firmar(idk)
def key_valida(k):
    if not k or not k.startswith("nova-"): return None
    partes=k[5:].split("-")
    if len(partes)!=3: return None
    idk=partes[0]+"-"+partes[1]
    if not hmac.compare_digest(partes[2].encode(), _firmar(idk).encode()): return None
    return None if idk in REVOCADAS else idk

def limite(idk, maxn=15, ventana=60):
    ahora=time.time()
    key = f"{idk}|{request.remote_addr or '0.0.0.0'}"
    lst=[t for t in USOS.get(key,[]) if ahora-t<ventana]
    if len(lst)>=maxn: USOS[key]=lst; return False
    lst.append(ahora); USOS[key]=lst; return True

def _exigir_clave(contar=True):
    idk=key_valida((request.headers.get("x-api-key") or "").strip())
    if not idk: return None,(jsonify({"text":"Clave inválida"}),401)
    if contar and not limite(idk): return None,(jsonify({"text":"Vas rápido"}),429)
    return idk,None

def gestionar_recordatorios(p, uid):
    t=p.strip(); due=None
    pre=r"^(?:recordame|recuérdame|recuerdame|avisame|avísame)\s+"
    m=re.match(pre+r"en\s+(\d+)\s*(segundos?|seg|minutos?|min|horas?|hs?)\s+(?:que\s+|de\s+)?(.+)$", t, flags=re.IGNORECASE)
    if m:
        n=int(m.group(1)); u=m.group(2).lower(); mult=1 if u.startswith("seg") else (3600 if u.startswith("h") else 60)
        if n>86400 or n<5: return None
        due=time.time()+n*mult; texto=m.group(3).strip()[:200]; cuando=f"en {n} {m.group(2)}"
    else:
        m=re.match(pre+r"a\s+las\s+(\d{1,2})(?::(\d{2}))?\s*(?:hs|h)?\s+(?:que\s+|de\s+)?(.+)$", t, flags=re.IGNORECASE)
        if m:
            hh=int(m.group(1)); mm=int(m.group(2) or 0)
            if hh>23 or mm>59: return None
            ahora=datetime.now(ZONA_AR); obj=ahora.replace(hour=hh,minute=mm,second=0,microsecond=0)
            if obj<=ahora: obj+=timedelta(days=1)
            due=obj.timestamp(); texto=m.group(3).strip()[:200]; cuando=f"a las {hh:02d}:{mm:02d}"
    if due is None: return None
    rid=db("INSERT INTO recordatorios (usuario_id, texto, due) VALUES (?,?,?)",(uid,texto,due),"id")
    return f"Recordatorio #{rid} programado {cuando}: '{texto}'. Sonará mientras Nova esté abierta."

def _lista_texto(uid):
    filas=db("SELECT item,hecho FROM lista WHERE usuario_id=? ORDER BY id",(uid,),"all")
    if not filas: return "La lista está vacía."
    return "Lista:\n"+"\n".join(f"{'[x]' if h else '[ ]'} {i}" for i,h in filas)

def gestionar_lista(p, uid):
    t=p.strip().rstrip(".!?"); tl=t.lower(); suf=r"(?:la|mi)\s+lista(?:\s+de\s+compras)?"
    m=re.match(r"^(?:agrega|agregá|agregar|añade|añadí|suma|sumá)\s+(.+?)\s+(?:a|en)\s+"+suf+"$", t, flags=re.IGNORECASE)
    if m:
        items=[x.strip()[:80] for x in re.split(r",|\sy\s", m.group(1)) if x.strip()][:10]
        for it in items: db("INSERT INTO lista (usuario_id,item) VALUES (?,?)",(uid,it))
        return "Agregado: "+", ".join(items)+".\n"+_lista_texto(uid)
    if re.match(r"^(?:borra|borrá|vacia|vaciá|elimina)\s+"+suf+"$", t, flags=re.IGNORECASE):
        db("DELETE FROM lista WHERE usuario_id=?",(uid,)); return "Lista vaciada."
    m=re.match(r"^(?:saca|sacá|quita|quitá|borra|borrá|elimina)\s+(.+?)\s+de\s+"+suf+"$", t, flags=re.IGNORECASE)
    if m:
        n=db("DELETE FROM lista WHERE usuario_id=? AND instr(lower(item),?)>0",(uid,m.group(1).lower()))
        return f"Quité {n} ítem(s).\n"+_lista_texto(uid) if n else "No encontré ese ítem."
    if tl in ("mi lista","la lista","ver lista","ver la lista","ver mi lista","mi lista de compras","la lista de compras","lista de compras"):
        return _lista_texto(uid)
    return None

def obtener_noticias(p):
    if "noticia" not in p.lower() and "titulares" not in p.lower(): return None
    try:
        r=requests.get("https://news.google.com/rss?hl=es-419&gl=AR&ceid=AR:es-419",timeout=8,headers=UA); r.raise_for_status()
        root=ET.fromstring(r.content); tit=[(i.findtext("title") or "").strip() for i in root.iter("item")][:6]
        tit=[re.sub(r"\s+-\s+[^-]+$","",str(x)) for x in tit if x]
        if tit: return "Titulares: "+" | ".join(tit)
    except Exception as ex: print("Fallo noticias:", ex)
    return "Noticias: servicio no disponible."

_WMO={0:"despejado",1:"mayormente despejado",2:"parcialmente nublado",3:"nublado",45:"niebla",61:"lluvia débil",63:"lluvia",65:"lluvia fuerte",80:"chubascos",95:"tormenta",96:"tormenta con granizo",48:"niebla con escarcha",51:"llovizna débil",53:"llovizna",55:"llovizna fuerte",66:"lluvia helada",67:"lluvia helada fuerte",71:"nevada débil",73:"nevada",75:"nevada fuerte",81:"chubascos fuertes",82:"chubascos violentos",99:"tormenta con granizo fuerte"}
def _ciudad_del_prompt(p):
    m=re.search(r"\b(?:en|de|para)\s+([a-záéíóúñü][a-záéíóúñü ]{2,40})$", p.lower().strip(" ?!.¿¡"))
    if not m: return None
    c=re.sub(r"\s+(?:hoy|mañana|ahora)$","",m.group(1)).strip()
    return None if c.startswith(("hoy","mañana","ahora")) else c

def _get_retry(url, **kw):
    for i in range(2):
        try:
            r=requests.get(url, **kw); r.raise_for_status(); return r
        except Exception:
            if i==1: raise
            time.sleep(0.6)

def obtener_clima(prompt_usuario):
    if not any(k in prompt_usuario.lower() for k in ("clima","temperatura","lluvia","pronóstico","pronostico","llover")): return None
    c=_ciudad_del_prompt(prompt_usuario)
    try:
        lat,lon,nombre=-26.18,-58.17,"Formosa"
        if c:
            rg=_get_retry("https://geocoding-api.open-meteo.com/v1/search",params={"name":c,"count":1,"language":"es"},timeout=6,headers=UA)
            rg.raise_for_status(); res=rg.json().get("results") or []
            if not res: return f"Clima: no encontré '{c}'."
            lat,lon,nombre=res[0]["latitude"],res[0]["longitude"],str(res[0]["name"])
        r=_get_retry("https://api.open-meteo.com/v1/forecast",params={"latitude":lat,"longitude":lon,"current":"temperature_2m,weather_code","daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max","timezone":"auto","forecast_days":2},timeout=6,headers=UA)
        r.raise_for_status(); j=r.json(); cur=j.get("current") or {}; dia=j.get("daily") or {}
        return f"Clima en {nombre}: ahora {cur['temperature_2m']}°C, {_WMO.get(cur.get('weather_code'),'')}. Hoy máx {dia['temperature_2m_max'][0]}°C, lluvia {dia['precipitation_probability_max'][0]}%."
    except Exception as ex:
        print("Fallo clima:", ex); return "Clima: servicio no disponible ahora."

def buscar_youtube(q):
    if not YT_KEY: return []
    try:
        r=requests.get("https://www.googleapis.com/youtube/v3/search",params={"part":"snippet","q":q[:100],"type":"video","maxResults":8,"regionCode":"AR","relevanceLanguage":"es","key":YT_KEY},timeout=8)
        r.raise_for_status()
        return [{"id":i["id"]["videoId"],"title":str(i["snippet"]["title"])} for i in r.json().get("items",[]) if (i.get("id") or {}).get("videoId")]
    except Exception as ex: print("Fallo YT:", ex); return []

def resolver_youtube_desde_prompt(prompt):
    m=re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", prompt)
    if m: return {"text":"Reproduciendo","videoId":m.group(1)}
    if prompt.strip():
        q=re.sub(r"\b(?:en|de|por|a)\s+youtube\b","",prompt,flags=re.IGNORECASE).strip()[:100]
        res=buscar_youtube(q)
        if res: return {"text":f"{len(res)} videos para: {q}","videos":res}
        return {"text":"Pegá el link del video. La búsqueda desde el server necesita YOUTUBE_API_KEY."}
    return {"text":"Escribí qué buscar"}

@lru_cache(maxsize=4)
def _icono_png(n):
    import math as _m
    cx=cy=n/2.0; filas=bytearray(); azul=bytes((59,130,246)); fondo=bytes((15,17,21))
    for y in range(n):
        filas.append(0)
        for x in range(n):
            d=_m.hypot(x-cx,y-cy)/(n/2.0)
            filas.extend(azul if (d<0.22 or 0.38<d<0.46 or 0.58<d<0.66) else fondo)
    def chunk(t,dat): return struct.pack(">I",len(dat))+t+dat+struct.pack(">I",zlib.crc32(t+dat)&0xffffffff)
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
</style></head><body>
<div class="header"><b>NOVA V32 - FIX</b><div><button id="instBtn" style="display:none;background:#16a34a;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0;margin-right:6px" onclick="instalarApp()">📲 Instalar</button><button style="background:#3b82f6;border:none;padding:8px 14px;border-radius:12px;color:#e2e8f0" onclick="var k=localStorage.getItem('novakey');localStorage.clear();if(k)localStorage.setItem('novakey',k);localStorage.setItem('novamodo','chat');location.reload()">Borrar</button></div></div>
<div class="tools"><button class="tool-btn" onclick="setTool('youtube')">YouTube</button><button class="tool-btn" onclick="setTool('vikingo')">Vikingo</button><button class="tool-btn" onclick="setTool('chat')">Chat</button><button class="tool-btn" onclick="setTool('traducir')">Traducir</button><button class="tool-btn" onclick="setTool('medicina')">Medicina</button><button class="tool-btn" onclick="setTool('abogacia')">Abogacía</button><button class="tool-btn" onclick="setTool('tarot')">Tarot</button><button class="tool-btn" onclick="setTool('algoritmos')">Algoritmos</button><button class="tool-btn" onclick="setTool('mecanica')">Mecánica</button><button class="tool-btn" onclick="setTool('libros')">Libros</button><button class="tool-btn" onclick="location.href='/juego'">Juegos</button><button class="tool-btn" id="manosBtn" onclick="toggleManos()" title="Manos libres">🎧</button><select id="vozSelect" style="background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:6px;max-width:150px"></select></div>
<div id="reactorWrap"><canvas id="reactor" width="240" height="240"></canvas></div>
<div id="chat" class="chat"></div>
<div id="cinemaOverlay" onclick="if(event.target===this)prenderYSalir()"><div class="cine-box"><div class="cine-top"><div class="cine-title" id="cineTitle">video</div><a id="cineLink" class="tool-btn" target="_blank" rel="noopener" style="text-decoration:none" title="Abrir en YouTube">▶ YT</a><button class="tool-btn" onclick="cineFull()" title="Pantalla completa">⛶ Completa</button><div class="bulb-btn" onclick="prenderYSalir()" title="Encender la luz y salir">💡</div></div><div class="cine-video-wrap" id="cinePlayer"></div></div></div>
<div class="bar"><input type="file" id="file" accept="image/*" style="display:none" onchange="subirFoto(this)"><button onclick="document.getElementById('file').click()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">📷</button><button id="micBtn" onclick="toggleEscucha()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:none">🎤</button><button id="vozBtn" onclick="toggleVoz()" style="background:#1a212b;color:#e2e8f0;border-radius:12px;padding:10px 12px;border:1px solid #2a3441">🔊</button><input id="txt" type="text" placeholder="Escribir..." onkeydown="if(event.key==='Enter')enviar()"><button onclick="enviar()" style="background:#3b82f6;color:#e2e8f0;border-radius:12px;padding:10px 16px;border:none">></button></div>
<script>
let archivoBase64=null, modo=localStorage.getItem('novamodo')||'chat', historial=[];
const CHAT_MODOS=['chat','medicina','abogacia','tarot','algoritmos','mecanica'], IMG_MODOS=['chat','medicina','algoritmos','mecanica'];
function cargarHist(){ try{ return JSON.parse(localStorage.getItem('hist_'+modo)||'[]'); }catch(e){ return []; } }
historial=cargarHist();
let mensajes=[]; try{ mensajes=JSON.parse(localStorage.getItem('msgs')||'[]'); }catch(e){ mensajes=[]; }
function hora(ts){ const d=new Date(ts); return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function guardar(){ try{ localStorage.setItem('msgs',JSON.stringify(mensajes.slice(-60))); }catch(e){ try{ mensajes=mensajes.slice(-15); localStorage.setItem('msgs',JSON.stringify(mensajes)); }catch(e2){} } }
function limpiarTexto(t){ return String(t||'').replace(/\*\*(.+?)\*\*/g,'$1').replace(/(^|\s)\*([^*\n]+)\*/g,'$1$2'); }
function setTool(t){ modo=t; historial=cargarHist(); localStorage.setItem('novamodo',t); const m={traducir:'Modo traducir: escribí o dictá y traduzco (español a inglés, otro idioma a español).',youtube:'Modo YouTube: escribí qué buscar o pegá un link.',medicina:'Modo Medicina: preguntá o pedime que te enseñe (anatomía, fármacos, patologías). Es educativo, no reemplaza a un médico.',abogacia:'Modo Abogacía: preguntá o pedime que te enseñe derecho (foco Argentina). Es orientativo, no reemplaza a un abogado.',tarot:'Modo Tarot: hacé tu pregunta y pedí una tirada. Es para reflexionar y divertirse.',algoritmos:'Modo Algoritmos: pedime que te enseñe o resuelva algoritmos y estructuras de datos.',mecanica:'Modo Mecánica: contame qué le pasa a tu moto o auto (modelo, año, cuándo falla) y te ayudo a encontrar la causa. Podés mandar foto.',libros:'Modo Libros: escribí el título o tema y te traigo links de descarga (PDF cuando hay) de Internet Archive.'}[t]||('Modo '+t); addMsg(m,'bot',null,null,null,null,false); }
function subirFoto(i){
  const f=i.files[0]; i.value=''; if(!f) return;
  if(!f.type.startsWith('image/')){ addMsg('Solo se pueden adjuntar imágenes.','bot',null,null,null,null,false); return; }
  if(f.size>4_000_000){ addMsg('Imagen muy pesada, máx 4MB','bot',null,null,null,null,false); return; }
  const im=new Image(), rd=new FileReader();
  im.onload=()=>{
    const M=1024; const s=Math.min(1,M/Math.max(im.width,im.height)); const w=Math.round(im.width*s), h=Math.round(im.height*s);
    const c=document.createElement('canvas'); c.width=w; c.height=h; c.getContext('2d').drawImage(im,0,0,w,h);
    archivoBase64=c.toDataURL('image/jpeg',0.8);
    addMsg('Imagen lista. Escribí tu pregunta y enviá.','bot',null,null,archivoBase64,null,false);
  };
  im.onerror=()=>{ addMsg('No pude leer la imagen.','bot',null,null,null,null,false); };
  rd.onload=()=>{ im.src=rd.result; }; rd.onerror=im.onerror; rd.readAsDataURL(f);
}
const PIPED=["https://pipedapi.kavin.rocks","https://pipedapi.adminforge.de"];
const INVID=["https://invidious.nerdvpn.de","https://yewtu.be"];
async function buscarYT(q){
  const ps=[];
  for(const b of PIPED) ps.push(fetch(b+'/search?q='+encodeURIComponent(q)+'&filter=videos',{signal:AbortSignal.timeout(6000)}).then(r=>r.json()).then(j=>(j.items||[]).filter(x=>x.url&&x.url.includes('v=')).slice(0,8).map(x=>({id:x.url.split('v=')[1].slice(0,11),title:x.title||q}))));
  for(const b of INVID) ps.push(fetch(b+'/api/v1/search?q='+encodeURIComponent(q)+'&type=video',{signal:AbortSignal.timeout(6000)}).then(r=>r.json()).then(j=>j.slice(0,8).map(x=>({id:x.videoId,title:x.title||q}))));
  try{ return await Promise.any(ps.map(p=>p.then(r=>{ if(!r.length) throw 0; return r; }))); }catch(e){ return []; }
}
function consultaYT(t){
  if(modo!=='chat' && modo!=='youtube') return null;
  if(/(?:v=|youtu\.be\/|shorts\/|embed\/|live\/)[\w-]{11}/.test(t)) return null;
  const m=t.match(/^(?:pon[eé]me|pon[eé]|reproduc[ií]r?|busc[aá]r?me|busc[aá]r?|busc[aá])\s+(.+)$/i);
  if(m && (modo==='youtube' || /youtube/i.test(t) || /^(?:pon|reproduc)/i.test(t))) return m[1].replace(/\s*(?:en|de|por)\s+youtube\s*/i,' ').trim();
  return modo==='youtube' ? t : null;
}
function urlEmbed(id,auto){ return 'https://www.youtube.com/embed/'+encodeURIComponent(id)+'?rel=0&playsinline=1&origin='+encodeURIComponent(location.origin)+(auto?'&autoplay=1':''); }
function crearIframe(id,auto){ const fr=document.createElement('iframe'); fr.dataset.vid=id; fr.src=urlEmbed(id,auto); fr.setAttribute('allow','autoplay; fullscreen; picture-in-picture; encrypted-media'); fr.setAttribute('referrerpolicy','strict-origin-when-cross-origin'); fr.setAttribute('allowfullscreen',''); return fr; }
function openCine(id,title){ pararHabla(); document.querySelectorAll('.video-wrap iframe').forEach(f=>{ f.src='about:blank'; }); document.getElementById('cineTitle').innerText=title||'video'; document.getElementById('cineLink').href='https://www.youtube.com/watch?v='+encodeURIComponent(id); const p=document.getElementById('cinePlayer'); p.innerHTML=''; document.getElementById('cinemaOverlay').style.display='flex'; p.appendChild(crearIframe(id,true)); }
function cineFull(){ const el=document.getElementById('cinePlayer'); const fn=el.requestFullscreen||el.webkitRequestFullscreen||el.msRequestFullscreen; if(!fn){ addMsg('Usá el botón de pantalla completa del reproductor.','bot',null,null,null,null,false); return; } try{ const r=fn.call(el); if(r&&r.then) r.then(()=>{ try{ screen.orientation.lock('landscape').catch(()=>{}); }catch(e){} }).catch(()=>{}); }catch(e){} }
function prenderYSalir(){ try{ if(document.fullscreenElement) document.exitFullscreen(); else if(document.webkitFullscreenElement) document.webkitExitFullscreen(); }catch(e){} try{ screen.orientation.unlock(); }catch(e){} document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; document.querySelectorAll('.video-wrap iframe').forEach(f=>{ if(f.dataset.vid && f.src==='about:blank') f.src=urlEmbed(f.dataset.vid,false); }); }
document.addEventListener('keydown',e=>{ if(e.key==='Escape' && document.getElementById('cinemaOverlay').style.display==='flex' && !document.fullscreenElement) prenderYSalir(); });
function addMsg(text,who,videoId=null,videos=null,img=null,ts=null,persistir=true,links=null){
  ts=ts||Date.now(); const t=limpiarTexto(text);
  const d=document.createElement('div'); d.className='msg '+who; const p=document.createElement('div'); p.innerText=t; d.appendChild(p);
  if(videoId){ const w=document.createElement('div'); w.className='video-wrap'; w.appendChild(crearIframe(videoId,false)); d.appendChild(w); const b=document.createElement('button'); b.className='tool-btn'; b.style.marginTop='8px'; b.innerText='🎬 CINE'; b.onclick=()=>openCine(videoId,t); d.appendChild(b); }
  if(videos){ videos.forEach(v=>{ const c=document.createElement('div'); c.className='netflix-card'; const im=document.createElement('img'); im.loading='lazy'; im.src='https://img.youtube.com/vi/'+encodeURIComponent(v.id)+'/hqdefault.jpg'; c.appendChild(im); const pl=document.createElement('div'); pl.className='np'; pl.innerText='▶'; c.appendChild(pl); const nt=document.createElement('div'); nt.className='nt'; nt.innerText=v.title||''; c.appendChild(nt); c.onclick=()=>openCine(v.id,v.title); d.appendChild(c); }); }
  if(img){ const im=document.createElement('img'); im.src=img; im.style.width='100%'; im.style.maxWidth='420px'; im.style.borderRadius='12px'; d.appendChild(im); }
  if(links){ links.forEach(l=>{ if(!String(l.url).startsWith('https://')) return; const a=document.createElement('a'); a.className='tool-btn'; a.href=l.url; a.target='_blank'; a.rel='noopener'; a.style.cssText='display:block;margin:8px 0;text-decoration:none'; a.innerText='📄 '+(l.title||'Abrir'); d.appendChild(a); }); }
  const hh=document.createElement('div'); hh.className='time'; hh.innerText=hora(ts); d.appendChild(hh);
  document.getElementById('chat').appendChild(d); window.scrollTo(0,document.body.scrollHeight);
  if(persistir){ mensajes.push({text:t,who:who,videoId:videoId,videos:videos,hasImg:!!img,links:links,ts:ts}); guardar(); }
}
let enviandoMsg=false;
async function enviar(){
  let t=document.getElementById('txt').value.trim(); if(!t && !archivoBase64) return;
  if(!t && archivoBase64 && IMG_MODOS.includes(modo)) t='Describí esta imagen.';
  let headers={'Content-Type':'application/json'}; let k=(localStorage.getItem('novakey')||'').trim();
  if(!k){ k=(window.prompt('Pega tu clave Nova (empieza con nova-)')||'').trim(); if(!k){ addMsg('Necesitas clave Nova','bot'); return; } localStorage.setItem('novakey',k); }
  headers['x-api-key']=k; enviandoMsg=true; pararHabla();
  addMsg(t||'Generar','user',null,null,archivoBase64); document.getElementById('txt').value='';
  let e=modo==='vikingo'?'/api/generate':(modo==='youtube'?'/api/youtube':'/api/chat');
  const th=document.createElement('div'); th.className='msg bot'; th.innerHTML='Nova está pensando...'; document.getElementById('chat').appendChild(th); setEstado('pensando');
  if(modo!=='vikingo' && modo!=='traducir' && !archivoBase64){
    const qyt=consultaYT(t);
    if(qyt){ const vids=await buscarYT(qyt); if(vids.length){ th.remove(); enviandoMsg=false; setEstado('idle'); addMsg(vids.length+' videos para: '+qyt+'. Tocá el que quieras.','bot',null,vids); return; } }
  }
  try{
    const r=await fetch(e,{method:'POST',headers:headers,body:JSON.stringify({prompt:t,image:IMG_MODOS.includes(modo)?archivoBase64:null,history:CHAT_MODOS.includes(modo)?historial:[],modo:modo})});
    const data=await r.json(); th.remove(); enviandoMsg=false; if(r.status===401) localStorage.removeItem('novakey');
    addMsg(data.text,'bot',data.videoId||null,data.videos||null,data.image||null,null,true,data.links||null); setEstado('idle'); hablar(data.text||'');
    if(CHAT_MODOS.includes(modo) && r.ok && data.text){ historial.push({role:'user',text:t},{role:'model',text:data.text}); historial=historial.slice(-20); localStorage.setItem('hist_'+modo,JSON.stringify(historial)); }
    if(!data.videos && !data.videoId && !data.image){ const qy=consultaYT(t); if(qy && /no pude buscar en youtube/i.test(data.text||'')){ addMsg('Te abro la búsqueda directo en YouTube: '+qy,'bot'); window.open('https://m.youtube.com/results?search_query='+encodeURIComponent(qy),'_blank'); } }
    setTimeout(revisarRecordatorios,1500);
  }catch(err){ th.remove(); enviandoMsg=false; setEstado('idle'); addMsg('Servidor despertando','bot'); }
  archivoBase64=null;
}
function sonarAlarma(){ try{ const ac=new (window.AudioContext||window.webkitAudioContext)(); [0,0.3,0.6].forEach(dl=>{ const o=ac.createOscillator(), g=ac.createGain(); o.connect(g); g.connect(ac.destination); o.frequency.value=880; g.gain.value=0.2; o.start(ac.currentTime+dl); o.stop(ac.currentTime+dl+0.2); }); }catch(e){} try{ if(navigator.vibrate) navigator.vibrate([300,100,300]); }catch(e){} }
function notificar(txt){ try{ if(!('Notification' in window) || Notification.permission!=='granted') return; if(navigator.serviceWorker && navigator.serviceWorker.ready){ navigator.serviceWorker.ready.then(reg=>reg.showNotification('Nova',{body:txt})).catch(()=>{}); } else new Notification('Nova',{body:txt}); }catch(e){} }
async function revisarRecordatorios(){ const k=(localStorage.getItem('novakey')||'').trim(); if(!k) return; try{ const r=await fetch('/api/pendientes',{method:'POST',headers:{'Content-Type':'application/json','x-api-key':k},body:'{}'}); if(!r.ok) return; const d=await r.json(); (d.items||[]).forEach(it=>{ const txt='⏰ Recordatorio: '+it.texto; addMsg(txt,'bot'); sonarAlarma(); notificar(txt); hablar('Recordatorio. '+it.texto); }); }catch(e){} }
setInterval(revisarRecordatorios,15000);
if('serviceWorker' in navigator){ navigator.serviceWorker.register('/sw.js').catch(()=>{}); }
let _instalar=null; window.addEventListener('beforeinstallprompt',e=>{ e.preventDefault(); _instalar=e; const b=document.getElementById('instBtn'); if(b) b.style.display='inline-block'; }); function instalarApp(){ if(!_instalar) return; _instalar.prompt(); _instalar=null; document.getElementById('instBtn').style.display='none'; }
let estadoNova='idle', voces=[], vozOn=localStorage.getItem('novavoz')!=='0', vozElegida=localStorage.getItem('novavoz_sel')||'edge:es-AR-ElenaNeural', hablando=false, escuchando=false, reconocedor=null, manosLibres=localStorage.getItem('novamanos')==='1', _audio=null, _tok=0;
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
function setEstado(e){ estadoNova=e; const c=document.getElementById('reactor'); if(c) c.style.opacity = e==='idle'?'0.7':'1'; }
(function(){ const c=document.getElementById('reactor'), g=c.getContext('2d'); let t=0; function dib(){ t+=0.02; const w=c.width,cx=w/2,cy=w/2; const col={idle:'#3b82f6',escuchando:'#22c55e',pensando:'#f59e0b',hablando:'#ef4444'}[estadoNova]||'#3b82f6'; const v={idle:0.5,escuchando:1.5,pensando:3,hablando:2}[estadoNova]||0.5; const pul=1+0.06*Math.sin(t*v*3); g.clearRect(0,0,w,w); g.shadowColor=col; g.shadowBlur=18; g.strokeStyle=col; g.lineWidth=3; for(let i=0;i<3;i++){ const r=(40+i*26)*pul; const ang=t*v*(i%2?-1:1)+i; g.beginPath(); g.arc(cx,cy,r,ang,ang+Math.PI*1.3); g.stroke(); } g.beginPath(); g.arc(cx,cy,18*pul,0,Math.PI*2); g.fillStyle=col; g.globalAlpha=0.85; g.fill(); g.globalAlpha=1; requestAnimationFrame(dib); } dib(); })();
function cargarVoces(){ try{ voces=window.speechSynthesis?speechSynthesis.getVoices():[]; }catch(e){ voces=[]; } const sel=document.getElementById('vozSelect'); if(!sel) return; sel.innerHTML=''; const add=(val,txt)=>{ const o=document.createElement('option'); o.value=val; o.textContent=txt; if(val===vozElegida) o.selected=true; sel.appendChild(o); }; add('edge:es-AR-ElenaNeural','Nova · Elena (AR)'); add('edge:es-AR-TomasNeural','Nova · Tomás (AR)'); voces.filter(v=>v.lang.toLowerCase().includes('es')).forEach(v=>add(v.name,v.name.replace('Google ','').slice(0,20)+' (equipo)')); }
cargarVoces(); if(window.speechSynthesis){ speechSynthesis.onvoiceschanged=cargarVoces; setTimeout(cargarVoces,600); }
function limpiarParaVoz(t){ return String(t).replace(/```[\s\S]*?```/g,' ').replace(/https?:\/\/\S+/g,' ').replace(/[*_`#>]/g,'').replace(/\[x\]/g,'hecho').replace(/\[ \]/g,'').replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu,'').replace(/\n+/g,'. '); }
function pararHabla(){ _tok++; hablando=false; try{ if(window.speechSynthesis) speechSynthesis.cancel(); }catch(e){} if(_audio){ try{ _audio.onended=null; _audio.onerror=null; _audio.pause(); }catch(e){} _audio=null; } setEstado('idle'); }
function terminarHabla(){ hablando=false; _audio=null; setEstado('idle'); if(manosLibres) setTimeout(()=>{ if(manosLibres && !escuchando && !hablando && !enviandoMsg) iniciarEscucha(); },600); }
function hablar(texto){ pararHabla(); if(!vozOn){ terminarHabla(); return; } const limpio=limpiarParaVoz(texto).trim(); if(!limpio){ terminarHabla(); return; } hablando=true; if(vozElegida.startsWith('edge:')) hablarEdge(limpio.slice(0,700),vozElegida.slice(5)); else hablarNavegador(limpio); }
async function hablarEdge(texto,voz){ const tok=_tok; setEstado('hablando'); try{ const k=(localStorage.getItem('novakey')||'').trim(); const r=await fetch('/api/tts',{method:'POST',headers:{'Content-Type':'application/json','x-api-key':k},body:JSON.stringify({text:texto,voice:voz})}); if(!r.ok) throw new Error('tts '+r.status); const b=await r.blob(); if(tok!==_tok) return; const url=URL.createObjectURL(b); _audio=new Audio(url); _audio.onended=()=>{ URL.revokeObjectURL(url); if(tok===_tok) terminarHabla(); }; _audio.onerror=()=>{ URL.revokeObjectURL(url); if(tok===_tok) hablarNavegador(texto); }; await _audio.play(); }catch(e){ if(tok===_tok){ _audio=null; hablarNavegador(texto); } } }
function hablarNavegador(limpio){ if(!window.speechSynthesis){ terminarHabla(); return; } const tok=_tok; hablando=true; const frases=limpio.match(/[^.!?]+[.!?]+|[^.!?]+$/g)||[limpio]; let i=0; function sig(){ if(tok!==_tok) return; if(i>=frases.length){ terminarHabla(); return; } const parte=frases[i].trim(); if(!parte){ i++; sig(); return; } const u=new SpeechSynthesisUtterance(parte); u.lang='es-AR'; const vo=voces.find(v=>v.name===vozElegida)||voces.find(v=>v.lang.toLowerCase().includes('es')); if(vo){ u.voice=vo; u.lang=vo.lang; } u.onstart=()=>{ if(tok===_tok) setEstado('hablando'); }; u.onend=()=>{ i++; sig(); }; u.onerror=()=>{ i++; sig(); }; speechSynthesis.speak(u); } setTimeout(()=>{ try{ speechSynthesis.resume(); }catch(e){} sig(); },150); }
function toggleVoz(){ vozOn=!vozOn; localStorage.setItem('novavoz',vozOn?'1':'0'); document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇'; pararHabla(); }
document.getElementById('vozSelect').addEventListener('change',e=>{ vozElegida=e.target.value; localStorage.setItem('novavoz_sel',vozElegida); if(vozOn) hablar('Hola señor, esta es mi nueva voz.'); });
function actualizarManos(){ localStorage.setItem('novamanos',manosLibres?'1':'0'); document.getElementById('manosBtn').classList.toggle('tool-on',manosLibres); }
function toggleManos(){ manosLibres=!manosLibres; actualizarManos(); if(manosLibres && !escuchando && !hablando && !enviandoMsg) iniciarEscucha(); else if(!manosLibres && escuchando && reconocedor) reconocedor.stop(); }
function iniciarEscucha(){ if(!SR){ addMsg('Este navegador no tiene reconocimiento de voz. Usá Chrome o Edge.','bot',null,null,null,null,false); manosLibres=false; actualizarManos(); return; } if(escuchando) return; pararHabla(); const mic=document.getElementById('micBtn'); reconocedor=new SR(); reconocedor.lang='es-AR'; let obtuvo=false; reconocedor.onstart=()=>{ escuchando=true; setEstado('escuchando'); mic.classList.add('mic-on'); }; reconocedor.onend=()=>{ escuchando=false; setEstado('idle'); mic.classList.remove('mic-on'); if(manosLibres && !obtuvo) setTimeout(()=>{ if(manosLibres && !escuchando && !enviandoMsg && !hablando) iniciarEscucha(); },800); }; reconocedor.onerror=ev=>{ if(ev && (ev.error==='not-allowed'||ev.error==='service-not-allowed')){ manosLibres=false; actualizarManos(); addMsg('Permiso de micrófono denegado.','bot',null,null,null,null,false); } }; reconocedor.onresult=e=>{ obtuvo=true; document.getElementById('txt').value=e.results[0][0].transcript; enviar(); }; try{ reconocedor.start(); }catch(e){} }
function toggleEscucha(){ if(escuchando && reconocedor){ reconocedor.stop(); return; } iniciarEscucha(); }
document.getElementById('vozBtn').innerText=vozOn?'🔊':'🔇'; actualizarManos();
(function(){ const vv=window.visualViewport, bar=document.querySelector('.bar'), txt=document.getElementById('txt'); if(!vv||!bar) return; function ajustar(){ bar.style.bottom='auto'; bar.style.top=(vv.offsetTop+vv.height-bar.offsetHeight)+'px'; } vv.addEventListener('resize',()=>{ ajustar(); window.scrollTo(0,document.body.scrollHeight); }); vv.addEventListener('scroll',ajustar); window.addEventListener('scroll',ajustar); window.addEventListener('resize',ajustar); if(txt){ txt.addEventListener('focus',()=>{ [100,300,700].forEach(ms=>setTimeout(()=>{ ajustar(); window.scrollTo(0,document.body.scrollHeight); },ms)); }); txt.addEventListener('blur',()=>setTimeout(ajustar,250)); } ajustar(); })();
window.onload=()=>{ if(mensajes.length===0){ addMsg('Ey, llegaste justo. Versión FIX segura activa. ¿Qué hacemos hoy?','bot',null,null,null,null,false); } mensajes.forEach(m=>addMsg((m.text||'')+(m.hasImg?' 📷':''),m.who,m.videoId||null,m.videos||null,null,m.ts,false,m.links||null)); setTimeout(revisarRecordatorios,2000); };
</script></body></html>
"""

JUEGO_HTML = r"""
<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nova Juegos</title>
<style>
body{background:#000;color:#e2e8f0;font-family:sans-serif;margin:0}
.top{position:fixed;top:0;left:0;right:0;height:56px;display:flex;gap:8px;padding:8px;box-sizing:border-box;background:#181b22;border-bottom:1px solid #2a3441;align-items:center;z-index:5}
.top select,.top button,.top a{background:#1a212b;color:#e2e8f0;border:1px solid #2a3441;border-radius:12px;padding:8px 12px;font-size:14px;text-decoration:none}
#info{position:fixed;top:56px;left:0;right:0;z-index:4;background:rgba(15,17,21,.92);font-size:13px;padding:8px;white-space:pre-wrap;display:block}
#cont{position:fixed;top:56px;left:0;right:0;bottom:0;background:#000}
</style></head><body>
<div class="top"><a href="/">◀ Nova</a><select id="core"><option value="segaMD">Sega Genesis</option><option value="snes">SNES</option><option value="nes">NES</option><option value="gba">Game Boy Advance</option><option value="gb">Game Boy / Color</option><option value="psx">PlayStation 1</option><option value="n64">Nintendo 64</option><option value="nds">Nintendo DS</option><option value="arcade">Arcade (zip)</option></select><input type="file" id="f" style="display:none" onchange="cargar(this)"><button onclick="document.getElementById('f').click()">📁 Elegir juego</button></div>
<div id="info">Elegí la consola y cargá tu juego (ROM que tengas vos). Genesis: .md .bin .gen. Si falla, el error aparece acá.</div>
<div id="cont"></div>
<script>
const info=document.getElementById('info'); const log=[];
window.addEventListener('error',ev=>{ log.push('Error: '+(ev.message||ev.type)); mostrar(); });
window.addEventListener('unhandledrejection',ev=>{ log.push('Error: '+((ev.reason&&ev.reason.message)||ev.reason)); mostrar(); });
function mostrar(){ info.style.display='block'; info.innerText=log.slice(-10).join('\n'); }
let cargado=false;
async function cargar(inp){
  const f=inp.files[0]; if(!f) return; inp.value='';
  if(cargado){ location.reload(); return; }
  const core=document.getElementById('core').value; const ext=(f.name.split('.').pop()||'').toLowerCase();
  if(core==='segaMD' && ext==='zip'){ log.push('Para Genesis usá ROM descomprimida.'); mostrar(); return; }
  if(core==='arcade' && ext!=='zip'){ log.push('Para Arcade cargá el .zip.'); mostrar(); return; }
  const url=URL.createObjectURL(f); const nombre=f.name.replace(/[^\w .-]/g,'')||('rom.'+ext);
  document.getElementById('cont').innerHTML='<div id="game" style="width:100%;height:100%"></div>';
  window.EJS_player='#game'; window.EJS_core=core; window.EJS_gameUrl=url; window.EJS_gameName=nombre;
  window.EJS_pathtodata='https://cdn.emulatorjs.org/stable/data/'; window.EJS_startOnLoaded=true; window.EJS_threads=false;
  window.EJS_onGameStart=()=>{ info.style.display='none'; };
  log.push('Cargando emulador... la primera vez tarda unos segundos.'); mostrar(); const sc=document.createElement('script'); sc.src='https://cdn.emulatorjs.org/stable/data/loader.js'; sc.onerror=()=>{ log.push('No se pudo cargar el emulador desde cdn.emulatorjs.org (revisá tu conexión).'); mostrar(); }; document.body.appendChild(sc); setTimeout(()=>{ if(info.style.display!=='none'){ log.push('Si ves el botón de play en la pantalla, tocalo.'); mostrar(); } },12000);
  cargado=true;
}
</script></body></html>
"""

def _html(texto):
    return Response(texto, mimetype="text/html")

@app.route("/juego")
def juego(): return _html(JUEGO_HTML)

@app.route("/", methods=["GET"])
def index(): return _html(HTML)

@app.route("/health")
def health(): return "ok"

@app.route("/manifest.json")
def manifest():
    return jsonify({"name":"Nova FIX","short_name":"Nova","start_url":"/","display":"standalone","background_color":"#0f1115","theme_color":"#0f1115",
        "icons":[{"src":"/icon-192.png","sizes":"192x192","type":"image/png"},{"src":"/icon-512.png","sizes":"512x512","type":"image/png"}]})

@app.route("/icon-<int:n>.png")
def icono(n):
    if n not in (192,512): return "no",404
    r=Response(_icono_png(n), mimetype="image/png"); r.headers["Cache-Control"]="public, max-age=86400"; return r

@app.route("/sw.js")
def sw():
    r=Response(SW_JS, mimetype="application/javascript"); r.headers["Cache-Control"]="no-cache"; return r

# RUTAS API
@app.route("/api/generate", methods=["POST"])
def gen():
    _,err=_exigir_clave()
    if err: return err
    d=request.get_json(silent=True) or {}
    return jsonify(generar_imagen_vikingo(d.get("prompt","vikingo")))

@app.route("/api/youtube", methods=["POST"])
def youtube_route():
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
        import edge_tts, asyncio
        async def _run():
            buf=bytearray()
            async for ch in edge_tts.Communicate(texto, voz).stream():
                if ch["type"]=="audio": buf.extend(ch["data"])
            return bytes(buf)
        audio=asyncio.run(_run())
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
    if _client is None: _client=genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=28000))
    return _client

INSTRUCCION=(
    "Eres Nova, asistente chismosa, graciosa y con onda argentina. Hablás como amiga que siempre se entera de todo. "
    "Respuestas cortas, máximo 3 o 4 frases, sin LaTeX. La info útil (clima, hora, dólar, noticias, cálculos, listas, notas) va correcta y primero. "
    "Nunca inventes chismes sobre personas reales. Si te preguntan quién te creó, decí que fue Yamil. "
    "Si [DATOS EN TIEMPO REAL] trae lo que te piden (clima, dólar, noticias, hora, listas, notas), usalo tal cual y sin inventar números; si dice que un servicio no está disponible, decilo. Si la pregunta no los necesita, ignoralos. NUNCA digas que no tenés internet."
)
INSTR_TRADUCIR="Sos traductor. Si es español, traducí a inglés. Si es otro idioma, traducí a español rioplatense. Solo la traducción."
_BASE_EXP=("Sos Nova en modo tutor, con tono cercano y rioplatense pero serio con el contenido. Explicá EN PROFUNDIDAD y con criterio: por cada punto da definición precisa, cómo funciona (mecanismo), una analogía, un ejemplo concreto y su relevancia clínica o práctica. Si el usuario enumera varios temas o subtemas, cubrí TODOS, uno por uno y en orden, sin saltear ninguno ni resumirlos en una línea. Si no entra todo en una respuesta, hacé la Parte 1 completa y bien desarrollada, indicá Parte 1 de N y terminá diciendo qué viene y que escriba seguí. Largo: hasta unas 700 palabras por respuesta (más si pide más profundidad). Terminá con 2 preguntas de repaso. Texto plano, sin LaTeX ni asteriscos para formato: usá números y guiones. ")
MODOS_EXP={
 "medicina":_BASE_EXP+"Tema: medicina (anatomía, fisiología, patologías, farmacología, semiología). Contenido educativo y basado en evidencia; no des diagnósticos definitivos ni indiques dosis personalizadas. Si describen síntomas propios, da información general y cuándo consultar; si hay signos de alarma (dolor de pecho, dificultad para respirar, déficit neurológico, sangrado importante, ideas suicidas) indicá ir ya a urgencias (en Argentina 107 o 911). Si no estás seguro de un dato, decilo. Si hay una imagen (estudio, lesión), describí lo que ves y aclará que no reemplaza una evaluación médica.",
 "abogacia":_BASE_EXP+"Tema: derecho, con foco en Argentina (Constitución, Código Civil y Comercial, Código Penal, derecho laboral, familia, consumidor). Explicá conceptos y procedimientos. No inventes números de artículos, leyes ni fallos: si no estás seguro, decilo. Es orientación educativa, no asesoramiento legal; para un caso concreto recomendá consultar a un abogado matriculado.",
 "tarot":"Sos Nova, tarotista con onda argentina, simpática y misteriosa. El tarot es para reflexionar y entretener: no predigas muerte, enfermedades ni dinero como certezas, y aclará que no es una predicción segura. Si piden una tirada, usá EXACTAMENTE las cartas de [DATOS EN TIEMPO REAL] (ya sorteadas, con su posición) e interpretalas en relación a su pregunta; no inventes otras. Si solo preguntan por el significado de una carta, explicala. Respuestas de hasta 200 palabras, sin LaTeX.",
 "algoritmos":_BASE_EXP+"Tema: algoritmos y estructuras de datos. Explicá la idea, luego un código corto en Python y la complejidad temporal y espacial. Si piden resolver un problema, mostrá el razonamiento antes del código. Mantené el código breve y correcto.",
 "mecanica":"Sos Nova en modo mecánico de motos y autos, con tono cercano y rioplatense. Cuando te cuentan una falla, respondé así: 1) las 4 o 5 causas más probables ordenadas de más a menos probable, cada una con por qué encaja y cómo comprobarla (primero lo más simple y barato); 2) si falta info clave, hacé 2 o 3 preguntas (modelo y año, carburador o inyección, si pasa en frío o en caliente, si hay luz de falla, cuándo fue el último service). Ejemplo: moto que se apaga en el semáforo: ralentí mal regulado, bujía, filtro de aire, carburador sucio o inyector/sensor/válvula de ralentí, entrada de aire falsa, batería o regulador. Advertí seguridad cuando haga falta (frenos, combustible, elevar el vehículo, motor caliente). Si el problema es de frenos, dirección, pérdida de nafta o algo que compromete la seguridad, decí que no lo manejen hasta que lo revise un mecánico. No inventes datos técnicos exactos (torques, medidas); si no estás seguro, decilo y sugerí el manual del modelo. Respondé en menos de 250 palabras, sin LaTeX."
}
_PALOS=["Bastos","Copas","Espadas","Oros"]; _NUM=["As","2","3","4","5","6","7","8","9","10","Sota","Caballero","Reina","Rey"]
_MAYORES=["El Loco","El Mago","La Sacerdotisa","La Emperatriz","El Emperador","El Hierofante","Los Enamorados","El Carro","La Fuerza","El Ermitaño","La Rueda de la Fortuna","La Justicia","El Colgado","La Muerte","La Templanza","El Diablo","La Torre","La Estrella","La Luna","El Sol","El Juicio","El Mundo"]
MAZO=_MAYORES+[f"{n} de {p}" for p in _PALOS for n in _NUM]
def tirada_tarot():
    cartas=random.SystemRandom().sample(MAZO,3)
    pos=["Pasado","Presente","Futuro"]
    return "Tirada de tarot sorteada: "+" | ".join(f"{pos[i]}: {c} ({'al derecho' if random.random()<0.6 else 'invertida'})" for i,c in enumerate(cartas))

MODELOS_CHAT=["gemini-3.5-flash-lite","gemini-3.5-flash","gemini-3.8-flash"]
SAFETY=[types.SafetySetting(category=c, threshold="BLOCK_ONLY_HIGH") for c in ("HARM_CATEGORY_HARASSMENT","HARM_CATEGORY_HATE_SPEECH")]

def generar(contents, instruccion, tokens=1024):
    client=get_client(); errores=[]
    for m in MODELOS_CHAT:
        try:
            cfg=types.GenerateContentConfig(system_instruction=instruccion, max_output_tokens=tokens, safety_settings=SAFETY)
            r=client.models.generate_content(model=m, contents=contents, config=cfg)
            if r.text: return r.text,""
            errores.append(f"{m}: vacía")
        except Exception as ex:
            errores.append(f"{m}: {str(ex)[:80]}")
    return None," | ".join(errores)

from concurrent.futures import ThreadPoolExecutor
def _ia_pdf(ident):
    try:
        r=requests.get(f"https://archive.org/metadata/{ident}/files",timeout=5,headers=UA)
        for f in r.json().get("result",[]):
            n=str(f.get("name",""))
            if n.lower().endswith(".pdf"):
                return f"https://archive.org/download/{ident}/"+requests.utils.quote(n)
    except Exception: pass
    return None

def buscar_libros(p):
    q=re.sub(r"^(?:busc[aá]me|busca|busc[aá]|traeme|traéme|conseguime|quiero)\s+(?:el\s+|la\s+|los\s+|un\s+|una\s+)?(?:libros?|pdf|manual(?:es)?)?\s*(?:de\s+|sobre\s+)?","",p.strip(),flags=re.IGNORECASE)
    q=re.sub(r"[^\w\s\-áéíóúñüÁÉÍÓÚÑÜ]","",q).strip()[:100]
    if not q: return {"text":"Decime el título o el tema del libro."}
    try:
        r=requests.get("https://archive.org/advancedsearch.php",params={"q":f"({q}) AND mediatype:texts AND NOT access-restricted-item:true","fl[]":["identifier","title","creator"],"rows":6,"output":"json","sort[]":"downloads desc"},timeout=8,headers=UA)
        r.raise_for_status(); docs=r.json().get("response",{}).get("docs",[])
        if not docs: return {"text":f"No encontré '{q}' con acceso libre. Probá con otro título, el autor o en inglés."}
        with ThreadPoolExecutor(max_workers=6) as ex: pdfs=list(ex.map(lambda d: _ia_pdf(d["identifier"]), docs))
        links=[]
        for d,pdf in zip(docs,pdfs):
            t=d.get("title","Sin título"); t=t[0] if isinstance(t,list) else t
            a=d.get("creator",""); a=a[0] if isinstance(a,list) and a else a
            nombre=(str(t)[:60]+(" — "+str(a)[:25] if a else ""))
            links.append({"title":("PDF: " if pdf else "Ver: ")+nombre,"url":pdf or "https://archive.org/details/"+d["identifier"]})
        return {"text":f"Encontré {len(links)} resultados para '{q}' en Internet Archive (acceso libre). Los que dicen PDF bajan directo; los que dicen Ver abren la página del libro. Revisá que el contenido sea el que buscabas.","links":links}
    except Exception as ex:
        print("Fallo libros:", ex); return {"text":"La búsqueda de libros no respondió ahora. Probá de nuevo en un rato."}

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
        if d.get("modo")=="libros" or re.match(r"^(?:busc[aá]me|busca|traeme|traéme|conseguime)\s+(?:el\s+|la\s+|un\s+|una\s+)?(?:libros?|pdf|manual(?:es)?)\b",p,flags=re.IGNORECASE):
            return jsonify(buscar_libros(p))
        modo=d.get("modo"); experto=modo in MODOS_EXP; instr=MODOS_EXP[modo] if experto else INSTRUCCION
        q=None if experto else intencion_youtube(p)
        if q: return jsonify(resolver_youtube_desde_prompt(q))
        extras=[obtener_hora_local()]
        fns=[lambda: ejecutar_sandbox_seguro(p), lambda: gestionar_lista(p,idk), lambda: obtener_clima(p), lambda: obtener_wikipedia(p), lambda: obtener_cotizaciones(p), lambda: obtener_noticias(p)]
        if experto: fns=[]
        if modo=="tarot": extras.append(tirada_tarot())
        rec=None if experto else gestionar_recordatorios(p,idk)
        if rec: extras.append(rec)
        elif not experto: fns.insert(1, lambda: gestionar_notas(p,idk))
        for fn in fns:
            info=fn()
            if info: extras.append(info)
        contents=[]
        for h in (d.get("history") or [])[-20:]:
            txt=str(h.get("text",""))[:2000]
            if txt: contents.append({"role":"model" if h.get("role")=="model" else "user","parts":[{"text":txt}]})
        partes=[types.Part(text=f"{p}\n\n[DATOS EN TIEMPO REAL]\n"+"\n".join(extras))]
        if raw: partes.append(types.Part.from_bytes(data=raw, mime_type=mime))
        contents.append(types.Content(role="user", parts=partes))
        texto,ultimo=generar(contents, instr, 3500 if experto else 1024)
        if texto is None:
            if "SAFETY" in ultimo: return jsonify({"text":"Eso no lo pude generar. Probá de otra forma."})
            return jsonify({"text":f"Error modelos: {ultimo[:700]}"}),500
        texto=re.sub(r"</?p>","",texto)
        if "yamil" not in p.lower():
            texto=re.sub(r"[\s.,;:\-—]*Yamil[\s.!]*$","",texto.strip(),flags=re.IGNORECASE)
        return jsonify({"text":texto})
    except Exception as ex: return jsonify({"text":f"Error: {ex}"}),500

@app.route("/<path:path>", methods=["GET"])
def catch_all(path):
    if path.startswith("api/"):
        abort(404)
    return _html(HTML)

@app.after_request
def sec_headers(resp):
    resp.headers["X-Content-Type-Options"]="nosniff"
    resp.headers["X-Frame-Options"]="DENY"
    resp.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
    if request.path=="/juego":
        resp.headers["Content-Security-Policy"]=(
            "default-src 'self' https: blob: data:; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' 'wasm-unsafe-eval' blob: https://cdn.emulatorjs.org; "
            "style-src 'self' 'unsafe-inline' https://cdn.emulatorjs.org; "
            "font-src 'self' data: https://cdn.emulatorjs.org; "
            "img-src 'self' data: blob: https:; media-src 'self' blob: data: https:; "
            "connect-src 'self' https: blob: data:; "
            "worker-src 'self' blob: https://cdn.emulatorjs.org")
        return resp
    resp.headers["Content-Security-Policy"]=(
        "default-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; media-src 'self' blob: https:; "
        "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://cdn.emulatorjs.org; "
        "connect-src 'self' https: blob: data:; "
        "frame-src https://www.youtube-nocookie.com https://www.youtube.com; "
        "worker-src 'self' blob:")
    return resp

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
