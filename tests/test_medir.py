"""Controla que el corrector cuente bien, con ejemplos chicos hechos a mano."""

import pytest

from chequealo.detectores.base import siempre_posible
from chequealo.modelos import CasoPrueba, Etiqueta, Veredicto
from evals.medir import calcular_metricas, es_acierto, evaluar, main


def caso(id_: str, etiqueta: str) -> CasoPrueba:
    return CasoPrueba(
        id=id_, canal="sms", idioma="es", etiqueta=etiqueta,
        remitente="x", texto="texto de prueba", patron="prueba",
    )


@pytest.mark.parametrize(
    "etiqueta, veredicto, esperado",
    [
        (Etiqueta.ESTAFA, Veredicto.ESTAFA, True),
        (Etiqueta.ESTAFA, Veredicto.POSIBLE_ESTAFA, True),
        (Etiqueta.ESTAFA, Veredicto.INSUFICIENTE, False),
        (Etiqueta.ESTAFA, Veredicto.LEGITIMO, False),
        (Etiqueta.LEGITIMO, Veredicto.LEGITIMO, True),
        (Etiqueta.LEGITIMO, Veredicto.POSIBLE_ESTAFA, False),
        (Etiqueta.LEGITIMO, Veredicto.INSUFICIENTE, False),
    ],
)
def test_regla_estricta(etiqueta, veredicto, esperado):
    assert es_acierto(etiqueta, veredicto) is esperado


def test_metricas_con_ejemplo_a_mano():
    casos = [caso("d01", "estafa"), caso("d02", "estafa"), caso("d03", "legitimo"), caso("d04", "legitimo")]
    respuestas = {"d01": Veredicto.ESTAFA, "d02": Veredicto.LEGITIMO,
                  "d03": Veredicto.LEGITIMO, "d04": Veredicto.POSIBLE_ESTAFA}
    # Evaluamos con cualquier detector y después pisamos las respuestas a mano,
    # así sabemos exactamente qué números tienen que salir.
    resultados = evaluar(casos, lambda m: Veredicto.LEGITIMO)
    for r in resultados:
        r.veredicto = respuestas[r.caso.id]

    m = calcular_metricas(resultados)
    assert (m.estafas_detectadas, m.estafas, m.falsas_alarmas, m.legitimos) == (1, 2, 1, 2)
    assert m.deteccion == 0.5 and m.tasa_falsa_alarma == 0.5 and m.exactitud == 0.5
    assert not m.cumple_piso


def test_siempre_posible_no_pasa_el_piso():
    casos = [caso("d01", "estafa"), caso("d02", "legitimo")]
    m = calcular_metricas(evaluar(casos, siempre_posible))
    assert m.deteccion == 1.0 and m.tasa_falsa_alarma == 1.0
    assert not m.cumple_piso


def test_el_detector_no_ve_la_etiqueta():
    vistos = []
    evaluar([caso("d01", "estafa")], lambda m: vistos.append(m) or Veredicto.LEGITIMO)
    assert not hasattr(vistos[0], "etiqueta")


def test_set_reservado_exige_final():
    assert main(["--detector", "siempre_posible", "--set", "reservado"]) == 2
