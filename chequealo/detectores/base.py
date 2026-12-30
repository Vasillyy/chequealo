"""Detectores de referencia (baselines), sin IA.

Sirven para dos cosas:
1. Probar que el programa que mide funciona antes de tener un agente.
2. Tener una vara contra la cual comparar: si el agente de la etapa 3 no le
   gana claramente a estas reglas simples, algo anda mal.
"""

import re
from collections.abc import Callable

from chequealo.modelos import Mensaje, Veredicto

Detector = Callable[[Mensaje], Veredicto]


def siempre_posible(mensaje: Mensaje) -> Veredicto:
    """Responde POSIBLE ESTAFA a todo.

    Detecta el 100 % de las estafas pero da falsa alarma en el 100 % de los
    legítimos. Muestra por qué medimos las dos cosas a la vez.
    """
    return Veredicto.POSIBLE_ESTAFA


# Cada grupo es un tipo de señal. Contamos cuántos TIPOS aparecen, no cuántas palabras.
SENALES: dict[str, list[str]] = {
    "urgencia": [
        "urgente", "hoy", "24 horas", "48 horas", "48hs", "antes de", "inmediat",
        "suspend", "bloque", "vence", "within", "today", "expire", "immediately",
    ],
    "pide_datos": [
        "clave", "cbu", "dni", "tarjeta", "coordenadas", "token", "código",
        "password", "card", "sign in", "confirm your", "billing info",
    ],
    "dinero_facil": [
        "ganaste", "premio", "garantizad", "sorteo", "refund", "devolución",
        "bono", "earn", "ganar", "won",
    ],
    "pide_plata": [
        "transferir", "transferencia", "seña", "send £", "send $", "pay now",
        "abone", "pay the",
    ],
}

LINK = re.compile(r"https?://\S+|\b[\w-]+\.(com|net|info|top|co|online)(\.ar)?/\S*")


def palabras_clave(mensaje: Mensaje) -> Veredicto:
    """Regla simple: cuantos más tipos de señales sospechosas, más riesgo."""
    texto = f"{mensaje.asunto or ''} {mensaje.texto}".lower()

    if len(texto.strip()) < 15:
        return Veredicto.INSUFICIENTE

    tipos = sum(
        any(palabra in texto for palabra in palabras) for palabras in SENALES.values()
    )
    if LINK.search(texto):
        tipos += 1

    if tipos >= 3:
        return Veredicto.ESTAFA
    if tipos == 2:
        return Veredicto.POSIBLE_ESTAFA
    return Veredicto.LEGITIMO


DETECTORES: dict[str, Detector] = {
    "siempre_posible": siempre_posible,
    "palabras_clave": palabras_clave,
}
