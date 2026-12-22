"""Cálculos sobre las mediciones. Sin red ni GPU, para poder probarlos."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Peticion:
    id_alerta: str
    inicio_s: float
    latencia_s: float
    primer_token_s: float | None
    tokens_entrada: int
    tokens_salida: int
    # None, "conexion", "http", "tiempo_agotado" o "json_no_valido"
    error: str | None
    detalle: str | None = None


def percentil(valores: Sequence[float], p: float) -> float | None:
    """Percentil con interpolación lineal, igual que numpy por defecto."""
    if not valores:
        return None
    ordenados = sorted(valores)
    posicion = (len(ordenados) - 1) * p / 100
    abajo = math.floor(posicion)
    arriba = math.ceil(posicion)
    return ordenados[abajo] + (ordenados[arriba] - ordenados[abajo]) * (posicion - abajo)


def resumir(peticiones: Sequence[Peticion], duracion_s: float) -> dict:
    """Resumen de una repetición.

    Las latencias salen solo de las peticiones correctas. Hay que leerlas
    siempre junto al número de errores.
    """
    correctas = [p for p in peticiones if p.error is None]
    latencias = [p.latencia_s for p in correctas]
    primeros = [p.primer_token_s for p in correctas if p.primer_token_s is not None]
    errores = Counter(p.error for p in peticiones if p.error is not None)
    return {
        "peticiones": len(peticiones),
        "correctas": len(correctas),
        "errores": dict(errores),
        "duracion_s": duracion_s,
        "peticiones_por_s": len(correctas) / duracion_s,
        "tokens_por_s": sum(p.tokens_salida for p in peticiones) / duracion_s,
        "primer_token_p50_s": percentil(primeros, 50),
        "primer_token_p95_s": percentil(primeros, 95),
        "latencia_p50_s": percentil(latencias, 50),
        "latencia_p95_s": percentil(latencias, 95),
    }


def agrupar(repeticiones: Sequence[tuple[Sequence[Peticion], float]]) -> dict:
    """Junta las repeticiones de un nivel y guarda cuánto varían entre sí."""
    todas = [peticion for peticiones, _ in repeticiones for peticion in peticiones]
    total = resumir(todas, sum(duracion for _, duracion in repeticiones))
    ritmos = [resumir(p, d)["peticiones_por_s"] for p, d in repeticiones]
    total["peticiones_por_s_min"] = min(ritmos)
    total["peticiones_por_s_max"] = max(ritmos)
    return total
