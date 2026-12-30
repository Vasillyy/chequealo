"""Controles propios sobre un link, sin red: solo miramos cómo está escrito.

Estos controles funcionan aunque el dominio sea nuevo y ningún servicio lo
conozca todavía, que es justo lo que pasa con muchas campañas de phishing.
"""

import ipaddress
from urllib.parse import urlsplit

from chequealo.herramientas.extraer import dominio_registrable, normalizar
from chequealo.modelos import Gravedad, Senal

# Marca -> dominios oficiales. Si un dominio usa el nombre de la marca y no está
# en su lista, probablemente la está imitando.
MARCAS: dict[str, set[str]] = {
    "mercadopago": {"mercadopago.com", "mercadopago.com.ar"},
    "mpago": {"mercadopago.com", "mercadopago.com.ar"},
    "mercadolibre": {"mercadolibre.com", "mercadolibre.com.ar"},
    "arca": {"arca.gob.ar", "afip.gob.ar"},
    "afip": {"arca.gob.ar", "afip.gob.ar"},
    "anses": {"anses.gob.ar"},
    "bna": {"bna.com.ar"},
    "galicia": {"galicia.com.ar", "bancogalicia.com"},
    "santander": {"santander.com.ar", "santander.com"},
    "bbva": {"bbva.com.ar", "bbva.com"},
    "correoargentino": {"correoargentino.com.ar"},
    "andreani": {"andreani.com"},
    "personal": {"personal.com.ar"},
    "claro": {"claro.com.ar"},
    "movistar": {"movistar.com.ar"},
    "netflix": {"netflix.com"},
    "paypal": {"paypal.com"},
    "microsoft": {"microsoft.com", "live.com", "office.com"},
    "office365": {"microsoft.com", "office.com"},
    "outlook": {"outlook.com", "live.com"},
    "apple": {"apple.com", "icloud.com"},
    "icloud": {"icloud.com"},
    "amazon": {"amazon.com"},
    "usps": {"usps.com"},
    "ezpass": {"e-zpassny.com", "ezpassnj.com", "e-zpass.com"},
    "chase": {"chase.com"},
    "irs": {"irs.gov"},
    "docusign": {"docusign.com", "docusign.net"},
    "whatsapp": {"whatsapp.com", "wa.me"},
    "google": {"google.com", "google.com.ar"},
    "github": {"github.com"},
    "linkedin": {"linkedin.com"},
    "spotify": {"spotify.com"},
}
# Solo los dominios de la tabla de marcas. No agregamos los del set de prueba a
# mano: sería hacer trampa, el sistema "conocería" las respuestas del examen.
DOMINIOS_OFICIALES = set().union(*MARCAS.values())

TLD_SOSPECHOSOS = {"top", "xyz", "info", "online", "site", "click", "icu", "buzz", "live", "shop", "cfd", "sbs", "co"}
ACORTADORES = {"bit.ly", "tinyurl.com", "t.co", "cutt.ly", "is.gd", "rebrand.ly", "ow.ly", "shorturl.at"}
PALABRAS_GANCHO = {
    "seguridad", "seguro", "verificacion", "validar", "cuenta", "soporte", "premios", "pagos",
    "cobros", "tramites", "beneficios", "devolucion", "secure", "login", "verify", "update",
    "account", "billing", "support", "resolution", "refund", "redelivery", "passwordreset",
}


def es_dominio_oficial(url: str) -> bool:
    host = urlsplit(normalizar(url)).hostname or ""
    return host in DOMINIOS_OFICIALES or dominio_registrable(host) in DOMINIOS_OFICIALES


def _marca_imitada(registrable: str) -> str | None:
    nombre = registrable.split(".")[0]  # "mercadopago-verificacion"
    piezas = set(nombre.split("-"))
    for marca, oficiales in MARCAS.items():
        # Marcas cortas: tiene que ser una pieza exacta ("bna-homebanking"), para no
        # confundir "personal" con "personalizado". Marcas largas: alcanza con contenerla.
        aparece = marca in piezas if len(marca) <= 8 else marca in nombre
        if aparece and registrable not in oficiales:
            return marca
    return None


def analizar_link(url: str) -> list[Senal]:
    partes = urlsplit(normalizar(url))
    host = partes.hostname or ""
    registrable = dominio_registrable(host) or host
    senales: list[Senal] = []

    def agregar(codigo: str, gravedad: Gravedad, descripcion: str) -> None:
        senales.append(Senal(codigo=codigo, gravedad=gravedad, descripcion=descripcion))

    if "@" in partes.netloc:
        agregar("arroba_en_url", Gravedad.ALTA, "El link usa '@' para esconder el destino real.")
    try:
        ipaddress.ip_address(host)
        agregar("ip_en_url", Gravedad.ALTA, "El link apunta a una dirección IP en vez de a un nombre.")
    except ValueError:
        pass
    if "xn--" in host:
        agregar("punycode", Gravedad.ALTA, "El dominio usa letras raras que imitan a otras (homógrafo).")
    if marca := _marca_imitada(registrable):
        agregar("marca_imitada", Gravedad.ALTA, f"Usa el nombre '{marca}' pero no es un dominio oficial de esa marca.")
    if registrable in ACORTADORES:
        agregar("acortador", Gravedad.MEDIA, "Es un link acortado: no se ve a dónde lleva.")
    if registrable.rsplit(".", 1)[-1] in TLD_SOSPECHOSOS and registrable not in DOMINIOS_OFICIALES:
        agregar("tld_sospechoso", Gravedad.MEDIA, "Termina en una extensión muy usada en estafas.")
    piezas = set(registrable.split(".")[0].split("-"))
    if piezas & PALABRAS_GANCHO and registrable not in DOMINIOS_OFICIALES:
        agregar("palabra_gancho", Gravedad.MEDIA, "El dominio tiene palabras como 'seguridad' o 'login' para dar confianza.")
    if url.lower().startswith("http://"):  # solo si el mensaje lo escribió así
        agregar("sin_https", Gravedad.BAJA, "El link no usa conexión segura (https).")
    return senales
