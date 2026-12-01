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
    if any(k in tl for k in ("mis notas", "mis recordatorios", "qué notas tengo", "que notas tengo", "lee mis notas", "ver notas", "ver recordatorios")):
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
    for