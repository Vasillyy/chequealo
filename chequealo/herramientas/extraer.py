"""Encuentra los links dentro de un texto, sin abrirlos.

Busca tanto links completos (https://...) como dominios sueltos (andreani.com),
porque los estafadores a veces escriben el dominio sin "https://".
"""

import re
from urllib.parse import urlsplit

import tldextract

# Sin descargas: usa la lista de sufijos (.com, .com.ar, .gob.ar...) que trae la librería.
_extractor = tldextract.TLDExtract(suffix_list_urls=())

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_CANDIDATO = re.compile(
    r"""(?:https?://[^\s<>"']+)"""  # link completo
    r"""|(?:\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>"']*)?)""",  # dominio suelto
    re.IGNORECASE,
)
_PUNTUACION_FINAL = ".,;:!?)]}»\"'"


def dominio_registrable(host: str) -> str | None:
    """'x.arca-gob-ar.online' -> 'arca-gob-ar.online'. None si no es un dominio real."""
    partes = _extractor(host)
    if not partes.domain or not partes.suffix:
        return None
    return f"{partes.domain}.{partes.suffix}".lower()


def normalizar(link: str) -> str:
    """Agrega http:// si falta y pasa el host a minúsculas."""
    if not re.match(r"https?://", link, re.IGNORECASE):
        link = "http://" + link
    partes = urlsplit(link)
    return partes._replace(scheme=partes.scheme.lower(), netloc=partes.netloc.lower()).geturl()


def extraer_links(texto: str) -> list[str]:
    """Devuelve los links tal como están escritos, sin repetidos y en orden.

    No les agrega "http://" para no perder un dato: si el mensaje decía
    "http://" (sin la s) eso es una señal; si no decía nada, no lo es.
    """
    sin_emails = _EMAIL.sub(" ", texto)  # un mail no es un link
    vistos: dict[str, str] = {}  # clave en minúsculas -> link como estaba escrito
    for coincidencia in _CANDIDATO.finditer(sin_emails):
        link = coincidencia.group(0).rstrip(_PUNTUACION_FINAL)
        host = urlsplit(normalizar(link)).hostname or ""
        if dominio_registrable(host):  # descarta cosas como "archivo.pdf"
            vistos.setdefault(link.lower(), link)  # "Amazon.com" y "amazon.com" son el mismo
    return list(vistos.values())
