"""Tests de las herramientas de links. Ninguno usa internet: los servicios se simulan."""

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from chequealo.herramientas.dominio import analizar_link, es_dominio_oficial
from chequealo.herramientas.extraer import extraer_links
from chequealo.herramientas.revisar import revisar_links
from chequealo.herramientas.servicios import (
    consultar_safe_browsing, consultar_virustotal, edad_dominio_dias, sin_datos_extra,
)
from chequealo.modelos import EstadoServicio
from evals.medir import cargar_set

# ---------- Extraer ----------

def test_extrae_links_completos_y_dominios_sueltos():
    texto = "Entrá a https://banco-falso.com/login?id=3. O seguilo en andreani.com."
    assert extraer_links(texto) == ["https://banco-falso.com/login?id=3", "andreani.com"]


def test_no_confunde_mails_ni_archivos_con_links():
    assert extraer_links("Escribí a soporte@empresa.com y mirá Informe.pdf") == []


def test_no_repite_links_con_mayusculas_distintas():
    assert extraer_links("Amazon.com ... amazon.com") == ["Amazon.com"]


def test_encuentra_un_link_en_cada_mensaje_del_set_que_tiene_uno():
    for caso in cargar_set("desarrollo"):
        if "http" in caso.texto:
            assert extraer_links(caso.texto), caso.id

# ---------- Controles propios ----------

def codigos(url: str) -> set[str]:
    return {s.codigo for s in analizar_link(url)}


@pytest.mark.parametrize("url, esperado", [
    ("https://mercadopago-verificacion.com/x", "marca_imitada"),
    ("http://bna-homebanking-seguro.com", "marca_imitada"),
    ("https://xn--mercadoago-xyz.com", "punycode"),
    ("http://192.168.0.10/login", "ip_en_url"),
    ("https://www.google.com@estafa.com/", "arroba_en_url"),
    ("https://bit.ly/3abc", "acortador"),
    ("https://algo.top/pagar", "tld_sospechoso"),
    ("http://pagina.com", "sin_https"),
])
def test_detecta_senales(url, esperado):
    assert esperado in codigos(url)


@pytest.mark.parametrize("url", [
    "https://www.mercadopago.com.ar/activities",
    "https://github.com/settings/keys",
    "meet.google.com/abc-defg-hij",
    "andreani.com",  # sin https escrito: no es señal
])
def test_links_oficiales_o_normales_sin_senales(url):
    assert codigos(url) == set()


def test_marca_corta_no_da_falso_positivo():
    assert "marca_imitada" not in codigos("https://personalizados.com")


def test_reconoce_dominios_oficiales():
    assert es_dominio_oficial("https://www.mercadopago.com.ar/x")
    assert not es_dominio_oficial("https://mercadopago-verificacion.com")

# ---------- Servicios (simulados) ----------

def cliente_falso(responder) -> httpx.Client:
    """Un cliente HTTP que no sale a internet: cada pedido lo contesta `responder`."""
    return httpx.Client(transport=httpx.MockTransport(responder))


def test_safe_browsing_peligroso_y_sin_datos_personales():
    pedidos = []

    def responder(request):
        pedidos.append(json.loads(request.content))
        return httpx.Response(200, json={"matches": [{"threatType": "SOCIAL_ENGINEERING"}]})

    r = consultar_safe_browsing("https://x.com/a?email=juan@mail.com", "clave", cliente_falso(responder))
    assert r.estado is EstadoServicio.PELIGROSO and "SOCIAL_ENGINEERING" in r.detalle
    assert pedidos[0]["threatInfo"]["threatEntries"] == [{"url": "https://x.com/a"}]


def test_safe_browsing_sin_coincidencias():
    r = consultar_safe_browsing("https://x.com", "clave", cliente_falso(lambda req: httpx.Response(200, json={})))
    assert r.estado is EstadoServicio.SIN_REGISTROS


def test_safe_browsing_sin_clave_no_consulta():
    r = consultar_safe_browsing("https://x.com", None, cliente_falso(lambda req: pytest.fail("no debía consultar")))
    assert r.estado is EstadoServicio.NO_DISPONIBLE


@pytest.mark.parametrize("respuesta, estado", [
    (httpx.Response(404), EstadoServicio.SIN_REGISTROS),
    (httpx.Response(429), EstadoServicio.ERROR),
    (httpx.Response(200, json={"data": {"attributes": {"last_analysis_stats": {"malicious": 7, "suspicious": 1}}}}), EstadoServicio.PELIGROSO),
    (httpx.Response(200, json={"data": {"attributes": {"last_analysis_stats": {"malicious": 2, "suspicious": 1}}}}), EstadoServicio.SOSPECHOSO),
    (httpx.Response(200, json={"data": {"attributes": {"last_analysis_stats": {"malicious": 0, "harmless": 60}}}}), EstadoServicio.LIMPIO),
])
def test_virustotal(respuesta, estado):
    assert consultar_virustotal("x.com", "clave", cliente_falso(lambda req: respuesta)).estado is estado


def test_edad_del_dominio():
    hace_5_dias = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    datos = {"events": [{"eventAction": "registration", "eventDate": hace_5_dias}]}
    assert edad_dominio_dias("x.com", cliente_falso(lambda req: httpx.Response(200, json=datos))) == 5
    assert edad_dominio_dias("x.com", cliente_falso(lambda req: httpx.Response(500))) is None


def test_sin_datos_extra():
    assert sin_datos_extra("x.com/a?b=1#c") == "http://x.com/a"

# ---------- Lo más importante: nunca abrir el link ----------

SERVICIOS_PERMITIDOS = {"safebrowsing.googleapis.com", "www.virustotal.com", "rdap.org"}


def test_nunca_visita_el_link_del_mensaje(monkeypatch):
    monkeypatch.setenv("GOOGLE_SAFE_BROWSING_API_KEY", "clave")
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", "clave")
    hosts = []

    def responder(request):
        hosts.append(request.url.host)
        return httpx.Response(404)

    texto = "Validá tu cuenta en https://mercadopago-verificacion.com/validar?dni=123"
    revision, = revisar_links(texto, cliente=cliente_falso(responder))

    assert set(hosts) <= SERVICIOS_PERMITIDOS
    assert "marca_imitada" in {s.codigo for s in revision.senales}
    assert all(s.estado is not EstadoServicio.PELIGROSO for s in revision.servicios)


def test_dominio_nuevo_suma_senal(monkeypatch):
    monkeypatch.delenv("GOOGLE_SAFE_BROWSING_API_KEY", raising=False)
    monkeypatch.delenv("VIRUSTOTAL_API_KEY", raising=False)
    monkeypatch.setattr("chequealo.herramientas.revisar.load_dotenv", lambda: None)
    hace_3_dias = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()

    def responder(request):
        return httpx.Response(200, json={"events": [{"eventAction": "registration", "eventDate": hace_3_dias}]})

    revision, = revisar_links("https://cualquiera.com", cliente=cliente_falso(responder))
    assert revision.edad_dominio_dias == 3
    assert "dominio_nuevo" in {s.codigo for s in revision.senales}
