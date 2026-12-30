"""Junta todo: encuentra los links de un texto y revisa cada uno.

Uso desde la terminal:
    python -m chequealo.herramientas.revisar "texto del mensaje con un link"
    python -m chequealo.herramientas.revisar --sin-red "..."   # solo controles propios
"""

import argparse
import os
import sys
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

from chequealo.herramientas.dominio import analizar_link, es_dominio_oficial
from chequealo.herramientas.extraer import dominio_registrable, extraer_links, normalizar
from chequealo.herramientas.servicios import consultar_safe_browsing, consultar_virustotal, edad_dominio_dias
from chequealo.modelos import Gravedad, RevisionLink, Senal

DIAS_DOMINIO_NUEVO = 30
TIEMPO_MAXIMO_SEGUNDOS = 5  # si un servicio tarda más, seguimos sin él


def revisar_link(link: str, cliente: httpx.Client | None) -> RevisionLink:
    host = urlsplit(normalizar(link)).hostname or ""
    dominio = dominio_registrable(host) or host
    oficial = es_dominio_oficial(link)
    revision = RevisionLink(link=link, dominio=dominio, dominio_oficial=oficial, senales=analizar_link(link))

    if cliente is None:  # modo sin red
        return revision

    revision.servicios = [
        consultar_safe_browsing(link, os.getenv("GOOGLE_SAFE_BROWSING_API_KEY"), cliente),
        consultar_virustotal(dominio, os.getenv("VIRUSTOTAL_API_KEY"), cliente),
    ]
    if not oficial:  # no gastamos consultas en dominios que ya sabemos que son oficiales
        revision.edad_dominio_dias = edad_dominio_dias(dominio, cliente)
        if revision.edad_dominio_dias is not None and revision.edad_dominio_dias < DIAS_DOMINIO_NUEVO:
            revision.senales.append(Senal(
                codigo="dominio_nuevo", gravedad=Gravedad.ALTA,
                descripcion=f"El dominio fue creado hace solo {revision.edad_dominio_dias} días.",
            ))
    return revision


def revisar_links(texto: str, usar_red: bool = True, cliente: httpx.Client | None = None) -> list[RevisionLink]:
    links = extraer_links(texto)
    if not usar_red:
        return [revisar_link(link, None) for link in links]
    load_dotenv()  # lee las claves del archivo .env
    if cliente is not None:
        return [revisar_link(link, cliente) for link in links]
    with httpx.Client(timeout=TIEMPO_MAXIMO_SEGUNDOS) as nuevo:
        return [revisar_link(link, nuevo) for link in links]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Revisa los links de un texto sin abrirlos.")
    parser.add_argument("texto")
    parser.add_argument("--sin-red", action="store_true", help="Solo controles propios, sin consultar servicios.")
    args = parser.parse_args(argv)

    revisiones = revisar_links(args.texto, usar_red=not args.sin_red)
    if not revisiones:
        print("No encontré links en el texto.")
    for r in revisiones:
        print(f"\n🔗 {r.link}\n   Dominio: {r.dominio}{' (oficial)' if r.dominio_oficial else ''}")
        if r.edad_dominio_dias is not None:
            print(f"   Edad del dominio: {r.edad_dominio_dias} días")
        for s in r.senales:
            print(f"   ⚠️  [{s.gravedad.value}] {s.descripcion}")
        for s in r.servicios:
            print(f"   🛰️  {s.servicio}: {s.estado.value} — {s.detalle}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
