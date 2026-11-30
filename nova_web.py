def obtener_clima(prompt_usuario, history=None):
    palabras = ("clima", "temperatura", "lluvia", "llueve", "pronóstico", "pronostico", "calor", "frío", "frio", "humedad", "viento")
    texto_lower = prompt_usuario.lower().strip()
    es_consulta_clima = any(k in texto_lower for k in palabras)

    # Si no dice "clima" pero el mensaje previo sí trataba del clima y ahora puso una ciudad corta
    if not es_consulta_clima and history:
        ultimo_user = next((h.get("text", "").lower() for h in reversed(history) if h.get("role") == "user"), "")
        if any(k in ultimo_user for k in palabras) and len(texto_lower.split()) <= 4:
            es_consulta_clima = True
            prompt_usuario = f"clima en {prompt_usuario}"

    if not es_consulta_clima:
        return None

    lat, lon, lugar = _resolver_ubicacion(prompt_usuario)
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
            f"&timezone=America/Argentina/Buenos_Aires"
        )
        r = requests.get(url, timeout=8)
        r.raise_for_status()
        cur = (r.json() or {}).get("current") or {}
        if "temperature_2m" not in cur:
            return None
        estado = CLIMA_CODIGOS.get(cur.get("weather_code"), "condición variable")
        return (
            f"[DATOS METEOROLÓGICOS EN TIEMPO REAL - {lugar}]: "
            f"estado {estado}, temperatura {cur.get('temperature_2m')}°C, "
            f"sensación térmica {cur.get('apparent_temperature')}°C, "
            f"humedad {cur.get('relative_humidity_2m')}%, viento {cur.get('wind_speed_10m')} km/h."
        )
    except Exception:
        return None