"""Controla que el set de prueba esté bien armado (cantidad, balance, sin repetidos)."""

from collections import Counter

import pytest

from chequealo.modelos import Etiqueta
from evals.medir import cargar_set


@pytest.mark.parametrize("nombre, total", [("desarrollo", 40), ("reservado", 20)])
def test_cantidad_y_mitad_estafas(nombre, total):
    casos = cargar_set(nombre)
    assert len(casos) == total
    etiquetas = Counter(c.etiqueta for c in casos)
    assert etiquetas[Etiqueta.ESTAFA] == etiquetas[Etiqueta.LEGITIMO] == total // 2


@pytest.mark.parametrize("nombre", ["desarrollo", "reservado"])
def test_cubre_todos_los_canales_e_idiomas_en_ambas_etiquetas(nombre):
    casos = cargar_set(nombre)
    for etiqueta in Etiqueta:
        del_tipo = [c for c in casos if c.etiqueta is etiqueta]
        assert {c.canal.value for c in del_tipo} == {"mail", "sms", "whatsapp"}
        assert {c.idioma.value for c in del_tipo} == {"es", "en"}


def test_ids_unicos_y_con_prefijo_correcto():
    desarrollo, reservado = cargar_set("desarrollo"), cargar_set("reservado")
    ids = [c.id for c in desarrollo + reservado]
    assert len(ids) == len(set(ids))
    assert all(c.id.startswith("d") for c in desarrollo)
    assert all(c.id.startswith("r") for c in reservado)


def test_ningun_texto_repetido_entre_sets():
    textos_dev = {c.texto for c in cargar_set("desarrollo")}
    assert not textos_dev & {c.texto for c in cargar_set("reservado")}


def test_solo_los_mails_tienen_asunto():
    for caso in cargar_set("desarrollo") + cargar_set("reservado"):
        assert (caso.asunto is not None) == (caso.canal.value == "mail"), caso.id
