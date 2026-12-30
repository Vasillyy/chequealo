"""El corrector: le pasa cada mensaje del set a un detector y cuenta aciertos.

Uso:
    python -m evals.medir --detector palabras_clave
    python -m evals.medir --detector palabras_clave --set reservado --final
"""

import argparse
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from chequealo.detectores.base import DETECTORES, Detector
from chequealo.modelos import CasoPrueba, Etiqueta, Veredicto

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "datos"

# Piso para publicar (docs/spec.md, sección 8).
PISO_DETECCION = 0.90  # detectar al menos 9 de cada 10 estafas
PISO_FALSA_ALARMA = 0.10  # falsa alarma en menos de 1 de cada 10 legítimos

DETECTA_ESTAFA = {Veredicto.ESTAFA, Veredicto.POSIBLE_ESTAFA}


def cargar_set(nombre: str) -> list[CasoPrueba]:
    """Lee un archivo .jsonl (un mensaje por línea) y valida cada uno con Pydantic."""
    ruta = CARPETA_DATOS / f"{nombre}.jsonl"
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return [CasoPrueba.model_validate_json(linea) for linea in lineas if linea.strip()]


def es_acierto(etiqueta: Etiqueta, veredicto: Veredicto) -> bool:
    """Regla estricta.

    - Estafa: acierto si dijo ESTAFA o POSIBLE ESTAFA.
    - Legítimo: acierto solo si dijo LEGÍTIMO. Cualquier otra cosa
      (incluido INFORMACIÓN INSUFICIENTE) es una falsa alarma.
    """
    if etiqueta is Etiqueta.ESTAFA:
        return veredicto in DETECTA_ESTAFA
    return veredicto is Veredicto.LEGITIMO


@dataclass
class Resultado:
    caso: CasoPrueba
    veredicto: Veredicto

    @property
    def acierto(self) -> bool:
        return es_acierto(self.caso.etiqueta, self.veredicto)


@dataclass
class Metricas:
    estafas: int
    estafas_detectadas: int
    legitimos: int
    falsas_alarmas: int

    @property
    def deteccion(self) -> float:
        return self.estafas_detectadas / self.estafas if self.estafas else 0.0

    @property
    def tasa_falsa_alarma(self) -> float:
        return self.falsas_alarmas / self.legitimos if self.legitimos else 0.0

    @property
    def exactitud(self) -> float:
        total = self.estafas + self.legitimos
        aciertos = self.estafas_detectadas + (self.legitimos - self.falsas_alarmas)
        return aciertos / total if total else 0.0

    @property
    def cumple_piso(self) -> bool:
        return self.deteccion >= PISO_DETECCION and self.tasa_falsa_alarma < PISO_FALSA_ALARMA


def evaluar(casos: list[CasoPrueba], detector: Detector) -> list[Resultado]:
    # El detector recibe caso.mensaje(): el texto sin la respuesta correcta.
    return [Resultado(caso, detector(caso.mensaje())) for caso in casos]


def calcular_metricas(resultados: list[Resultado]) -> Metricas:
    estafas = [r for r in resultados if r.caso.etiqueta is Etiqueta.ESTAFA]
    legitimos = [r for r in resultados if r.caso.etiqueta is Etiqueta.LEGITIMO]
    return Metricas(
        estafas=len(estafas),
        estafas_detectadas=sum(r.acierto for r in estafas),
        legitimos=len(legitimos),
        falsas_alarmas=sum(not r.acierto for r in legitimos),
    )


def imprimir_informe(resultados: list[Resultado], nombre_detector: str, nombre_set: str) -> None:
    m = calcular_metricas(resultados)
    print(f"\n=== Detector: {nombre_detector} | Set: {nombre_set} ({len(resultados)} mensajes) ===\n")
    print(f"Estafas detectadas: {m.estafas_detectadas}/{m.estafas} ({m.deteccion:.0%})  [piso: ≥ {PISO_DETECCION:.0%}]")
    print(f"Falsas alarmas:     {m.falsas_alarmas}/{m.legitimos} ({m.tasa_falsa_alarma:.0%})  [piso: < {PISO_FALSA_ALARMA:.0%}]")
    print(f"Exactitud total:    {m.exactitud:.0%}")
    print(f"¿Cumple el piso?:   {'SÍ ✅' if m.cumple_piso else 'NO ❌'}")

    for campo in ("canal", "idioma"):
        grupos: dict[str, list[Resultado]] = defaultdict(list)
        for r in resultados:
            grupos[getattr(r.caso, campo).value].append(r)
        print(f"\nPor {campo}:")
        for valor, grupo in sorted(grupos.items()):
            g = calcular_metricas(grupo)
            print(f"  {valor:<9} detección {g.deteccion:>4.0%}   falsa alarma {g.tasa_falsa_alarma:>4.0%}")

    errores = [r for r in resultados if not r.acierto]
    print(f"\nErrores ({len(errores)}):")
    for r in errores:
        print(f"  {r.caso.id} [{r.caso.etiqueta.value} → {r.veredicto.value}] {r.caso.patron}")
    print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mide un detector contra el set de prueba.")
    parser.add_argument("--detector", choices=sorted(DETECTORES), required=True)
    parser.add_argument("--set", choices=["desarrollo", "reservado"], default="desarrollo")
    parser.add_argument("--final", action="store_true", help="Necesario para usar el set reservado.")
    args = parser.parse_args(argv)

    if args.set == "reservado" and not args.final:
        print("El set reservado es solo para la evaluación final. Agregá --final si de verdad es eso.")
        return 2

    resultados = evaluar(cargar_set(args.set), DETECTORES[args.detector])
    imprimir_informe(resultados, args.detector, args.set)
    return 0


if __name__ == "__main__":
    sys.exit(main())
