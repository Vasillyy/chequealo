"""Consultas a servicios externos. Ninguna abre el link del mensaje.

Privacidad: un link de phishing puede traer datos de la víctima en la parte
"?..." (por ejemplo "?email=juan@..."). Por eso:
- A Safe Browsing le mandamos el link SIN esa parte.
- A VirusTotal y a RDAP les mandamos SOLO el dominio.
Y nunca le pedimos a VirusTotal que escanee un link nuevo: eso lo haría
visitar el link y además lo dejaría visible para otros usuarios del servicio.
"""

from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx

from chequealo.herramientas.extraer import normalizar
from chequealo.modelos import EstadoServicio, ResultadoServicio

URL_SAFE_BROWSING = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
URL_VIRUSTOTAL = "https://www.virustotal.com/api/v3/domains/{dominio}"
URL_RDAP = "https://rdap.org/domain/{dominio}"
MINIMO_MOTORES_PELIGROSO = 3


def sin_datos_extra(link: str) -> str:
    """'https://x.com/a?email=juan#top' -> 'https://x.com/a'"""
    partes = urlsplit(normalizar(link))
    return partes._replace(query="", fragment="").geturl()


def consultar_safe_browsing(link: str, clave: str | None, cliente: httpx.Client) -> ResultadoServicio:
    nombre = "Google Safe Browsing"
    if not clave:
        return ResultadoServicio(servicio=nombre, estado=EstadoServicio.NO_DISPONIBLE, detalle="Falta GOOGLE_SAFE_BROWSING_API_KEY")
    cuerpo = {
        "client": {"clientId": "chequealo", "clientVersion": "0.1"},
        "threatInfo": {
            "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE", "POTENTIALLY_HARMFUL_APPLICATION"],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": sin_datos_extra(link)}],
        },
    }
    try:
        respuesta = cliente.post(URL_SAFE_BROWSING, params={"key": clave}, json=cuerpo)
        respuesta.raise_for_status()
    except httpx.HTTPError as error:
        return ResultadoServicio(servicio=nombre, estado=EstadoServicio.ERROR, detalle=type(error).__name__)

    coincidencias = respuesta.json().get("matches", [])
    if coincidencias:
        tipos = sorted({c["threatType"] for c in coincidencias})
        return ResultadoServicio(servicio=nombre, estado=EstadoServicio.PELIGROSO, detalle=", ".join(tipos))
    # Safe Browsing no distingue "limpio" de "no lo conozco": solo sabe lo que está en su lista.
    return ResultadoServicio(servicio=nombre, estado=EstadoServicio.SIN_REGISTROS, detalle="No está en la lista de Google")


def consultar_virustotal(dominio: str, clave: str | None, cliente: httpx.Client) -> ResultadoServicio:
    nombre = "VirusTotal"
    if not clave:
        return ResultadoServicio(servicio=nombre, estado=EstadoServicio.NO_DISPONIBLE, detalle="Falta VIRUSTOTAL_API_KEY")
    try:
        respuesta = cliente.get(URL_VIRUSTOTAL.format(dominio=dominio), headers={"x-apikey": clave})
        if respuesta.status_code == 404:
            return ResultadoServicio(servicio=nombre, estado=EstadoServicio.SIN_REGISTROS, detalle="Dominio desconocido para VirusTotal")
        respuesta.raise_for_status()
    except httpx.HTTPError as error:
        # 429 = pasamos el límite gratis (4 consultas por minuto)
        return ResultadoServicio(servicio=nombre, estado=EstadoServicio.ERROR, detalle=type(error).__name__)

    stats = respuesta.json()["data"]["attributes"].get("last_analysis_stats", {})
    maliciosos, sospechosos = stats.get("malicious", 0), stats.get("suspicious", 0)
    detalle = f"{maliciosos} motores lo marcan malicioso, {sospechosos} sospechoso"
    # Unos pocos motores se equivocan seguido (ej: eicar.org, sitio legítimo, tiene 2 marcas).
    if maliciosos >= MINIMO_MOTORES_PELIGROSO:
        estado = EstadoServicio.PELIGROSO
    elif maliciosos + sospechosos > 0:
        estado = EstadoServicio.SOSPECHOSO
    else:
        estado = EstadoServicio.LIMPIO
    return ResultadoServicio(servicio=nombre, estado=estado, detalle=detalle)


def edad_dominio_dias(dominio: str, cliente: httpx.Client) -> int | None:
    """Cuántos días tiene el dominio, según el registro público (RDAP). No necesita clave.

    Un dominio creado hace pocos días es una señal fuerte: las campañas de
    phishing suelen registrar dominios nuevos y abandonarlos rápido.
    """
    try:
        respuesta = cliente.get(URL_RDAP.format(dominio=dominio), follow_redirects=True)
        respuesta.raise_for_status()
        eventos = respuesta.json().get("events", [])
    except (httpx.HTTPError, ValueError):
        return None
    for evento in eventos:
        if evento.get("eventAction") == "registration":
            creado = datetime.fromisoformat(evento["eventDate"].replace("Z", "+00:00"))
            return (datetime.now(timezone.utc) - creado).days
    return None
